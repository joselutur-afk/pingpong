import json, pickle
from datetime import datetime, timedelta as _td
from db import conn
from model import feats, BASE, K

def ts(s): return datetime.fromisoformat(s.replace("Z", "+00:00"))
def precio(a, corte):
    b = [x for x in a if ts(x[0]) < corte]
    return max(b, key=lambda x: x[0])[1] if b else None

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

for off in (1.0, 0.5):
    print(f"\n=== a {off}h")
    for P in (0.55, 0.58, 0.60, 0.62):
        for E in (0.0, 0.03, 0.05):
            n = 0; b = 0.0
            for r in todo:
                corte = ts(r["start"]) - _td(hours=off)
                o1, o2 = precio(r["a1"], corte), precio(r["a2"], corte)
                if o1 is None or o2 is None: continue
                for p, o in ((r["p1"], o1), (r["p2"], o2)):
                    if o < 1.50 or p < P or p * o - 1 < E: continue
                    n += 1
                    b += (o - 1) if ((p == r["p1"] and r["win"] == 1) or (p == r["p2"] and r["win"] == 0)) else -1
            print(f"  p>={P:.2f} edge>={E:.0%}  n={n:4d}  ROI={(b/n*100 if n else 0):+6.1f}%")
