import json, pickle
from datetime import datetime, timedelta as _td
from db import conn
from model import feats, BASE, K

def ts(s): return datetime.fromisoformat(s.replace("Z", "+00:00"))

med = json.load(open("med.json"))
sc, lr = pickle.load(open("model.pkl", "rb"))
_, _, ratings = pickle.load(open("bt.pkl", "rb"))
c = conn(); tp = tn = 0; tb = 0.0
for dia in sorted(med.keys()):
    d = med[dia]; d.sort(key=lambda r: r["start"])
    n = 0; b = 0.0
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
            req = 1.03 / p2
            ser = sorted([(ts(t), pr) for t, pr in a if ini <= ts(t) <= fin])
            pr = None
            for i in range(len(ser) - 1):
                if ser[i][1] >= req and ser[i + 1][1] >= req:
                    pr = ser[i][1]; break
            if pr is None: continue
            gano = (p2 == p and win == 1) or (p2 != p and win == 0)
            n += 1; b += (pr - 1) if gano else -1
    print(f"{dia}  n={n:4d}  ROI={(b/n*100 if n else 0):+6.1f}%")
    tp += n; tb += b
print(f"\nTOTAL  n={tp}  ROI={(tb/tp*100 if tp else 0):+.1f}%")
