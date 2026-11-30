import asyncio, os, time
from datetime import datetime, timedelta, timezone
from db import conn
from model import predict

MIN_PROB = float(os.getenv("MIN_PROB", "0.52"))
MAX_PROB = float(os.getenv("MAX_PROB", "0.80"))
FAIR_MIN = float(os.getenv("FAIR_MIN", "1.25"))
SCAN_MIN = float(os.getenv("SCAN_MIN", "30"))
TOPE = int(os.getenv("TOPE", "6"))

def _espacia():
    hoy = datetime.now(timezone.utc).date().isoformat()
    try:
        d, n = open("odds.uso").read().split()
        n = int(n)
    except Exception:
        d, n = hoy, 0
    if d != hoy:
        n = 0
    restantes = max(1, 8 - n)
    horas = max(0.5, 24 - datetime.now(timezone.utc).hour)
    seg = max(150, horas * 3600 / restantes)
    try:
        t = float(open("odds.ts").read())
    except Exception:
        t = 0.0
    if time.time() - t < seg:
        return False
    open("odds.ts", "w").write(str(time.time()))
    return True

def _cupo(tope=8):
    hoy = datetime.now(timezone.utc).date().isoformat()
    try:
        d, n = open("odds.uso").read().split()
        n = int(n)
    except Exception:
        d, n = hoy, 0
    if d != hoy:
        d, n = hoy, 0
    if n >= tope:
        return False
    open("odds.uso", "w").write(f"{d} {n + 1}")
    return True

def _refresca_ids(c, ahora):
    import httpx
    try:
        r = httpx.get("https://api.oddspapi.io/v4/odds-by-tournaments",
                      params={"tournamentIds": "36349", "bookmaker": "stake",
                              "apiKey": os.getenv("ODDSPAPI_KEY")}, timeout=40)
        fx = r.json()
    except Exception:
        return
    if not isinstance(fx, list):
        return
    import vivo2
    fin = (ahora + timedelta(minutes=180)).isoformat()
    filas = c.execute("SELECT id, p1_id, p2_id, start_date FROM matches WHERE start_date BETWEEN ? AND ?",
                      (ahora.isoformat(), fin)).fetchall()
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
            c.execute("""INSERT INTO stake_ids(match_id, sr_id, visto) VALUES(?,?,?)
                         ON CONFLICT(match_id) DO UPDATE SET sr_id=excluded.sr_id, visto=excluded.visto""",
                      (m["id"], vivo2.sr_id(fid), ahora.isoformat()))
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
            match_id INTEGER PRIMARY KEY, sr_id TEXT, visto TEXT)""")
        if _espacia() and _cupo():
            _refresca_ids(c, now)
        n_ok = 0
        for p, m, side in cand:
            if n_ok >= TOPE:
                break
            faltan = (datetime.fromisoformat(m["start_date"].replace("Z", "+00:00")) - now).total_seconds() / 60
            if faltan < 5:
                continue
            fila = c.execute("SELECT sr_id FROM stake_ids WHERE match_id=?", (m["id"],)).fetchone()
            precio = 1 / p
            if fila:
                est = vivo2.estado_cache(fila["sr_id"])
                if isinstance(est, dict):
                    if not est["disponible"]:
                        continue
                    mp = est["p1"] if side == 0 else est["p2"]
                    if mp >= p / 1.0908:
                        continue
                    precio = 1 / (mp * 1.08)
                    if precio < 1.50:
                        continue
            dup = c.execute("""SELECT 1 FROM signals WHERE match_id=? AND side=?
                               AND created_at > ?""",
                            (m["id"], side, (now - timedelta(minutes=60)).isoformat())).fetchone()
            if dup:
                continue
            c.execute("""INSERT INTO signals(match_id,side,p_model,price,edge,created_at)
                         VALUES(?,?,?,?,?,?)""",
                      (m["id"], side, p, 1 / p, p * precio - 1, now.isoformat()))
            n_ok += 1
        c.commit()

async def loop():
    while True:
        try:
            await scan()
        except Exception as e:
            print("scan", e)
        await asyncio.sleep(SCAN_MIN * 60)
