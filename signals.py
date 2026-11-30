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
        import vivo
        con = _espacia() and _cupo()
        mapa = None
        if con:
            try:
                mapa = vivo.vivo()
            except Exception as e:
                print("fallo odds", e, flush=True)
                mapa = None
            if mapa is None:
                con = False
        n_ok = 0
        for p, m, side in cand:
            if n_ok >= TOPE:
                break
            faltan = (datetime.fromisoformat(m["start_date"].replace("Z", "+00:00")) - now).total_seconds() / 60
            if faltan < 5:
                continue
            precio = 1 / p
            if con:
                n1 = c.execute("SELECT name FROM players WHERE id=?", (m["p1_id"],)).fetchone()["name"]
                n2 = c.execute("SELECT name FROM players WHERE id=?", (m["p2_id"],)).fetchone()["name"]
                t1, t2 = vivo.norm(n1.split()[0]), vivo.norm(n2.split()[0])
                if len(t1) < 3 or len(t2) < 3:
                    continue
                req = 1.03 / p
                hallado = None
                for (slug, hora), (pr1, pr2) in mapa.items():
                    sl = slug.lower()
                    if t1 not in sl or t2 not in sl:
                        continue
                    if abs((vivo.ts(hora) - vivo.ts(m["start_date"])).total_seconds()) > 900:
                        continue
                    hallado = pr1 if sl.index(t1) < sl.index(t2) else pr2
                    break
                if hallado is None or hallado < req:
                    continue
                precio = hallado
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
