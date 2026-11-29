import json, pickle
from datetime import datetime, timedelta as _td
from db import conn
from model import feats, BASE, K

def ts(s): return datetime.fromisoformat(s.replace("Z", "+00:00"))

med = json.load(open("med.json"))
sc, lr = pickle.load(open("model.pkl", "rb"))
_, _, ratings = pickle.load(open("bt.pkl", "rb"))
c = conn(); todo = []
for dia in sorted(med.keys()):
    d = med[dia]; d.sort(key=lambda r: r["start"])
    for r in d:
        m = c.execute("SELECT * FROM matches WHERE id=?", (r["mid"],)).fetchone()
        e1 = ratings.get(m["p1_id"], BASE); e2 = ratings.get(m["p2_id"], BASE)
        p = float(lr.predict_proba(sc.transform([feats(c, m, e1, e2)]))[0][1])
        r["p1"], r["p2"] = p, 1 - p
        ke = K * (0.5 + abs(m["score1"] - m["score2"]) / 6.0)
        exp = 1 / (1 + 10 ** ((e2 - e1) / 400)); win = 1 if m["score1"] > m["score2"] else 0
        ratings[m["p1_id"]] = e1 + ke * (win - exp)
        ratings[m["p2_id"]] = e2 + ke * ((1 - win) - (1 - exp))
    todo += d

for P in (0.55, 0.58, 0.62):
    for MG in (0.03, 0.06):
        n = sin = dentro = 0; b = 0.0
        for r in todo:
            ini = ts(r["start"]) - _td(minutes=60)
            fin = ts(r["start"]) + _td(minutes=45)
            for p, a in ((r["p1"], r["a1"]), (r["p2"], r["a2"])):
                if p < P: continue
                req = (1 + MG) / p
                ser = sorted([(ts(t), pr) for t, pr in a if ini <= ts(t) <= fin])
                golpe = next(((t, pr) for t, pr in ser if pr >= req), None)
                if not golpe: sin += 1; continue
                t, pr = golpe; n += 1
                if t > ts(r["start"]): dentro += 1
                gano = (p == r["p1"] and r["win"] == 1) or (p == r["p2"] and r["win"] == 0)
                b += (pr - 1) if gano else -1
        print(f"p>={P:.2f} m>={MG:.0%}  cruzan={n:4d}  no_cruzan={sin:4d}  en_juego={dentro:4d}  ROI={(b/n*100 if n else 0):+6.1f}%")
