import math
from db import conn
from model import BASE, K

CORTE = "2026-09-16T00:00:00Z"
LN2 = math.log(2)

def elo(r1, r2, win, marg):
    ke = K * (0.5 + marg / 6.0)
    exp = 1 / (1 + 10 ** ((r2 - r1) / 400))
    return r1 + ke * ((1.0 if win else 0.0) - exp), r2 + ke * ((0.0 if win else 1.0) - (1 - exp))

with conn() as c:
    rows = c.execute("SELECT p1_id,p2_id,start_date,score1,score2 FROM matches WHERE score1 IS NOT NULL AND score2 IS NOT NULL ORDER BY start_date").fetchall()
    ratings = {}
    for m in rows:
        if m["start_date"] >= CORTE: break
        r1 = ratings.get(m["p1_id"], BASE); r2 = ratings.get(m["p2_id"], BASE)
        win = m["score1"] > m["score2"]
        ratings[m["p1_id"]], ratings[m["p2_id"]] = elo(r1, r2, win, abs(m["score1"] - m["score2"]))
    ll = 0.0; n = 0; acc = 0
    for m in rows:
        if m["start_date"] < CORTE: continue
        r1 = ratings.get(m["p1_id"], BASE); r2 = ratings.get(m["p2_id"], BASE)
        p = min(max(1 / (1 + 10 ** ((r2 - r1) / 400)), 1e-9), 1 - 1e-9)
        win = m["score1"] > m["score2"]
        y = 1 if win else 0
        ll += -(y * math.log(p) + (1 - y) * math.log(1 - p))
        acc += 1 if (p > 0.5) == win else 0
        n += 1
        ratings[m["p1_id"]], ratings[m["p2_id"]] = elo(r1, r2, win, abs(m["score1"] - m["score2"]))
    print("n", n, "logloss elo", round(ll / n, 4), "ln2", round(LN2, 4), "acierto", round(acc / n, 4))
