import json, pickle
from datetime import datetime, timedelta as _td
from db import conn
from model import feats, BASE, K

def ts(s): return datetime.fromisoformat(s.replace("Z", "+00:00"))

med = json.load(open("med.json"))
sc, lr = pickle.load(open("model.pkl", "rb"))
_, _, ratings = pickle.load(open("bt.pkl", "rb"))
c = conn()
for dia in sorted(med.keys()):
    d = med[dia]; d.sort(key=lambda r: r["start"])
    pre = [0, 0.0]; den = [0, 0.0]
    for r in d:
        m = c.execute("SELECT * FROM matches WHERE id=?", (r["mid"],)).fetchone()
        e1 = ratings.get(m["p1_id"], BASE); e2 = ratings.get(m["p2_id"], BASE)
        p = float(lr.predict_proba(sc.transform([feats(c, m, e1, e2)]))[0][1])
        ke = K * (0.5 + abs(m["score1"] - m["score2"]) / 6.0)
        exp = 1 / (1 + 10 ** ((e2 - e1) / 400)); win = 1 if m["score1"] > m["score2"] else 0
        ratings[m["p1_id"]] = e1 + ke * (win - exp)
        ratings[m["p2_id"]] = e2 + ke * ((1 - win) - (1 - exp))
        ini = ts(r["start"]) - _td(minutes=60); fin = ts(r["start"]) + _td(minutes=45)
        for p2, a in ((p, r["a1"]), (1 - p, r["a2"])):
            if p2 < 0.62: continue
            ser = sorted([(ts(t), pr) for t, pr in a if ini <= ts(t) <= fin])
            golpe = next(((t, pr) for t, pr in ser if pr >= 1.03 / p2), None)
            if not golpe: continue
            t, pr = golpe
            gano = (p2 == p and win == 1) or (p2 != p and win == 0)
            v = (pr - 1) if gano else -1
            (den if t > ts(r["start"]) else pre)[0] += 1
            (den if t > ts(r["start"]) else pre)[1] += v
    n = pre[0] + den[0]; b = pre[1] + den[1]
    print(f"{dia}  n={n:4d}  ROI={(b/n*100 if n else 0):+6.1f}%   (antes {pre[0]:3d} / juego {den[0]:3d})")
