import asyncio, os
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
DIV_EXCL = set(x.strip() for x in os.getenv("DIV_EXCL", "A12,A18").split(",") if x.strip())

def _div(m):
    return (m["tournament_name"] or "")[11:14]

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
        _carga_ids(c, ahora=now)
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
    # Las tablas stake_ids y candidatos las crea db.init(), que bot.py llama al arrancar.
    c.execute("DELETE FROM stake_ids WHERE visto < ?",
              ((ahora - timedelta(hours=6)).isoformat(),))
    c.commit()
    print("ids disponibles:", c.execute("SELECT COUNT(*) FROM stake_ids").fetchone()[0], flush=True)












