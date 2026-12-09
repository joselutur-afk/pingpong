import asyncio, os, time
from datetime import datetime, timedelta, timezone
from db import conn
from model import predict

MIN_PROB = float(os.getenv("MIN_PROB", "0.52"))
MAX_PROB = float(os.getenv("MAX_PROB", "0.80"))
EDGE_MIN = float(os.getenv("EDGE_MIN", "0.0"))
EDGE_MAX = float(os.getenv("EDGE_MAX", "0.50"))
EDGE_MIN_V = float(os.getenv("EDGE_MIN_V", "0.0"))
EDGE_MAX_V = float(os.getenv("EDGE_MAX_V", "0.06"))
LIVE_MEJORA = float(os.getenv("LIVE_MEJORA", "0.10"))
LIVE_MIN = float(os.getenv("LIVE_MIN", "8"))
LIVE_PMIN = float(os.getenv("LIVE_PMIN", "0.60"))
PRE_MAX_ODDS = float(os.getenv('PRE_MAX_ODDS', '1.80'))
LIVE_MIN_ODDS = float(os.getenv('LIVE_MIN_ODDS', '1.80'))
LIVE_MAX_ODDS = float(os.getenv('LIVE_MAX_ODDS', '2.00'))
R_MIN = float(os.getenv("R_MIN", "0.90"))
R_MAX = float(os.getenv("R_MAX", "1.06"))
MAX_MP = float(os.getenv("MAX_MP", "0.93"))
FAIR_MIN = float(os.getenv("FAIR_MIN", "1.25"))
SCAN_MIN = float(os.getenv("SCAN_MIN", "30"))
TOPE = int(os.getenv("TOPE", "6"))
ODDS_CUPO = int(os.getenv("ODDS_CUPO", "20"))  # llamadas diarias a oddspapi (dia UTC)
DIV_EXCL = set(x.strip() for x in os.getenv("DIV_EXCL", "A12,A18").split(",") if x.strip())

def _div(m):
    return (m["tournament_name"] or "")[11:14]

def _uso_hoy():
    hoy = datetime.now(timezone.utc).date().isoformat()
    try:
        d, n = open("odds.uso").read().split()
        n = int(n)
    except Exception:
        d, n = hoy, 0
    return hoy, (n if d == hoy else 0)

def _espacia():
    # Reparte el cupo que queda hoy entre los segundos que faltan hasta medianoche UTC.
    _, n = _uso_hoy()
    restantes = ODDS_CUPO - n
    if restantes <= 0:
        return False
    ahora = datetime.now(timezone.utc)
    medianoche = datetime.combine(ahora.date() + timedelta(days=1), datetime.min.time(), timezone.utc)
    seg = max(150, (medianoche - ahora).total_seconds() / restantes)
    try:
        t = float(open("odds.ts").read())
    except Exception:
        t = 0.0
    return time.time() - t >= seg

def _anota_llamada(gastada=True):
    # odds.ts marca el ultimo intento (para espaciar); odds.uso cuenta solo las peticiones que llegaron a oddspapi.
    open("odds.ts", "w").write(str(time.time()))
    if gastada:
        hoy, n = _uso_hoy()
        open("odds.uso", "w").write(f"{hoy} {n + 1}")

def _refresca_ids(c, ahora):
    import httpx
    try:
        r = httpx.get("https://api.oddspapi.io/v4/odds-by-tournaments",
                      params={"tournamentIds": "36349", "bookmaker": "stake",
                              "apiKey": os.getenv("ODDSPAPI_KEY")}, timeout=40)
    except Exception:
        _anota_llamada(gastada=False)
        return
    _anota_llamada()
    try:
        fx = r.json()
    except Exception:
        return
    if not isinstance(fx, list):
        return
    import vivo2
    fin = (ahora + timedelta(minutes=45)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ini = (ahora - timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M:%SZ")
    filas = c.execute("SELECT id, p1_id, p2_id, start_date FROM matches WHERE start_date BETWEEN ? AND ?",
                      (ini, fin)).fetchall()
    for m in filas:
        n1 = c.execute("SELECT name FROM players WHERE id=?", (m["p1_id"],)).fetchone()
        n2 = c.execute("SELECT name FROM players WHERE id=?", (m["p2_id"],)).fetchone()
        if not n1 or not n2:
            continue
        t1, t2 = vivo2.norm(n1["name"].split()[0]), vivo2.norm(n2["name"].split()[0])
        if len(t1) < 3 or len(t2) < 3:
            continue
        for f in fx:
            if not isinstance(f, dict):
                continue
            st = (f.get("bookmakerOdds") or {}).get("stake") or {}
            slug = (st.get("bookmakerFixtureId") or "").lower()
            fid, hora = f.get("fixtureId") or "", f.get("startTime") or ""
            if not slug or not fid or not hora:
                continue
            if t1 not in slug or t2 not in slug:
                continue
            d = abs((vivo2.ts(hora) - vivo2.ts(m["start_date"])).total_seconds())
            if d > 900:
                continue
            c.execute("""INSERT INTO stake_ids(match_id, sr_id, visto, url) VALUES(?,?,?,?)
                         ON CONFLICT(match_id) DO UPDATE SET sr_id=excluded.sr_id, visto=excluded.visto, url=excluded.url""",
                      (m["id"], vivo2.sr_id(fid), ahora.isoformat(), "https://stake.com/es/sports/table-tennis/czech-republic/czech-liga-pro/" + slug))
            break
    c.commit()

async def scan():
    with conn() as c:
        now = datetime.now(timezone.utc)
        floor_ = (now + timedelta(minutes=5)).isoformat()
        soon = (now + timedelta(minutes=32)).isoformat()
        pend = c.execute("""SELECT * FROM matches WHERE start_date BETWEEN ? AND ?
                            AND score1 IS NULL AND p1_id<>p2_id""", (floor_, soon)).fetchall()
        cand = []
        for m in pend:
            if _div(m) in DIV_EXCL:
                continue
            pm = predict(c, m)
            for side, p in enumerate([pm, 1 - pm]):
                if not (MIN_PROB <= p <= MAX_PROB):
                    continue
                if 1 / p < FAIR_MIN:
                    continue
                cand.append((p, m, side))
        print("scan", len(pend), len(cand), flush=True)
        cand.sort(key=lambda x: x[1]["start_date"])
        if not cand:
            return
        import vivo2
        c.execute("""CREATE TABLE IF NOT EXISTS stake_ids(
            match_id INTEGER PRIMARY KEY, sr_id TEXT, visto TEXT, url TEXT)""")
        _carga_ids(c, ahora=now)
        if _espacia():
            _refresca_ids(c, now)
        cerr = c.execute("""SELECT k.match_id, s.sr_id, m.tournament_name, k.mp, m.start_date FROM candidatos k
                            JOIN stake_ids s ON s.match_id = k.match_id
                            JOIN matches m ON m.id = k.match_id
                            WHERE m.start_date BETWEEN ? AND ?""",
                         ((now - timedelta(minutes=45)).isoformat(), now.isoformat())).fetchall()
        for r in cerr:
            if (r["tournament_name"] or "")[11:14] in DIV_EXCL:
                continue
            est = vivo2.estado_cache(r["sr_id"])
            if isinstance(est, dict) and est["disponible"]:
                c.execute("UPDATE candidatos SET mp=? WHERE match_id=? AND side=0", (est["p1"], r["match_id"]))
                c.execute("UPDATE candidatos SET mp=? WHERE match_id=? AND side=1", (1 - est["p1"], r["match_id"]))
                m2 = c.execute("SELECT id FROM matches WHERE id=?", (r["match_id"],)).fetchone()
                if m2:
                    for lado, pv, pm in (
                        (0, est["p1"], c.execute("SELECT p_model FROM candidatos WHERE match_id=? AND side=0", (r["match_id"],)).fetchone()),
                        (1, est["p2"], c.execute("SELECT p_model FROM candidatos WHERE match_id=? AND side=1", (r["match_id"],)).fetchone())):
                        if not pm:
                            continue
                        p = pm["p_model"]
                        if not (MIN_PROB <= p <= MAX_PROB) or pv > 0.90:
                            continue
                        if p < LIVE_PMIN:
                            continue
                        pvivo = 1 / pv
                        if pvivo < LIVE_MIN_ODDS or pvivo > LIVE_MAX_ODDS:
                            continue
                        mejora = ((r["mp"] or 0) / pv - 1) if r["mp"] else 9
                        if mejora < LIVE_MEJORA:
                            continue
                        arrancado = (now - datetime.fromisoformat(r["start_date"].replace("Z", "+00:00"))).total_seconds() / 60
                        if arrancado > LIVE_MIN:
                            continue
                        e = p * pvivo - 1
                        if e < EDGE_MIN_V or e > EDGE_MAX_V:
                            continue
                        if c.execute("SELECT 1 FROM signals WHERE match_id=? AND side=? AND tipo=1", (r["match_id"], lado)).fetchone():
                            continue
                        c.execute("INSERT INTO signals(match_id,side,p_model,price,edge,created_at,price_mercado,tipo) VALUES(?,?,?,?,?,?,?,1)",
                                  (r["match_id"], lado, p, 1 / p, p * pvivo - 1, now.isoformat(), pvivo))
        n_ok = 0
        for p, m, side in cand:
            if n_ok >= TOPE:
                break
            faltan = (datetime.fromisoformat(m["start_date"].replace("Z", "+00:00")) - now).total_seconds() / 60
            if faltan < 1:
                continue
            fila = c.execute("SELECT sr_id FROM stake_ids WHERE match_id=?", (m["id"],)).fetchone()
            mp = None
            if fila:
                est = vivo2.estado_cache(fila["sr_id"])
                if est == "caducado":
                    pass
                if isinstance(est, dict) and est["disponible"]:
                    mp = est["p1"] if side == 0 else est["p2"]
            if mp is None:
                prev = c.execute("SELECT mp FROM candidatos WHERE match_id=? AND side=?", (m["id"], side)).fetchone()
                if prev and prev["mp"]:
                    mp = prev["mp"]
            c.execute("""INSERT INTO candidatos(match_id, side, p_model, mp0, mp, paso, ts)
                         VALUES(?,?,?,?,?,?,?)
                         ON CONFLICT(match_id, side) DO UPDATE SET
                           mp=COALESCE(excluded.mp, mp), paso=COALESCE(excluded.paso, paso), ts=excluded.ts""",
                      (m["id"], side, p, mp, mp,
                       (None if mp is None else (1 if p / mp <= R_MAX else 0)), now.isoformat()))
            if mp is None:
                continue
            if mp > MAX_MP:
                continue
            r = p / mp
            if r > R_MAX:
                continue
            precio = 1 / mp
            if precio > PRE_MAX_ODDS:
                continue
            e = p * precio - 1
            if e < EDGE_MIN or e > EDGE_MAX:
                continue
            dup = c.execute("""SELECT 1 FROM signals WHERE match_id=? AND side=?
                               AND created_at > ? AND tipo=0""",
                            (m["id"], side, (now - timedelta(minutes=60)).isoformat())).fetchone()
            if dup:
                continue
            c.execute("""INSERT INTO signals(match_id,side,p_model,price,edge,created_at,price_mercado)
                         VALUES(?,?,?,?,?,?,?)""",
                      (m["id"], side, p, precio, e, now.isoformat(),
                       precio))
            n_ok += 1
        c.commit()

async def loop():
    while True:
        try:
            await scan()
        except Exception as e:
            print("scan", e)
        await asyncio.sleep(SCAN_MIN * 60)


def _carga_ids(c, ahora):
    c.execute("""CREATE TABLE IF NOT EXISTS stake_ids(
        match_id INTEGER PRIMARY KEY, sr_id TEXT, visto TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS candidatos(match_id INT, side INT, p_model REAL, mp REAL, mp0 REAL, paso INT, ts TEXT, PRIMARY KEY(match_id, side))""")
    try:
        c.execute("ALTER TABLE candidatos ADD COLUMN mp0 REAL")
    except Exception:
        pass
    try:
        c.execute("ALTER TABLE stake_ids ADD COLUMN url TEXT")
    except Exception:
        pass
    c.execute("DELETE FROM stake_ids WHERE visto < ?",
              ((ahora - timedelta(hours=6)).isoformat(),))
    c.commit()
    print("ids disponibles:", c.execute("SELECT COUNT(*) FROM stake_ids").fetchone()[0], flush=True)












