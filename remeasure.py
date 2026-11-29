import json, pickle, sys
from datetime import datetime, timedelta as _td
from db import conn
from model import feats, BASE, K

def ts(s): return datetime.fromisoformat(s.replace("Z", "+00:00"))
def precio(a, corte):
    b = [x for x in a if ts(x[0]) < corte]
    return max(b, key=lambda x: x[0])[1] if b else None

DIA = sys.argv[1] if len(sys.argv) > 1 else "2026-09-16"
d = json.load(open("med.json"))[DIA]
d.sort(key=lambda r: r["start"])
sc, lr = pickle.load(open("model.pkl", "rb"))
_, _, ratings = pickle.load(open("bt.pkl", "rb"))
c = conn()
for r in d:
    m = c.execute("SELECT * FROM matches WHERE id=?", (r["mid"],)).fetchone()
    e1 = ratings.get(m["p1_id"], BASE); e2 = ratings.get(m["p2_id"], BASE)
    p = float(lr.predict_proba(sc.transform([feats(c, m, e1, e2)]))[0][1])
    r["p1"], r["p2"] = p, 1 - p
    ke = K * (0.5 + abs(m["score1"] - m["score2"]) / 6.0)
    exp = 1 / (1 + 10 ** ((e2 - e1) / 400)); win = 1 if m["score1"] > m["score2"] else 0
    ratings[m["p1_id"]] = e1 + ke * (win - exp)
    ratings[m["p2_id"]] = e2 + ke * ((1 - win) - (1 - exp))
json.dump({DIA: d}, open(f"med_new_{DIA}.json", "w"))
print("recalculado", len(d), "media p", round(sum(x["p1"] for x in d) / len(d), 3))
for off in (1.0, 0.5):
    fila = []
    for r in d:
        corte = ts(r["start"]) - _td(hours=off)
        o1, o2 = precio(r["a1"], corte), precio(r["a2"], corte)
        if o1 is None or o2 is None: continue
        fila.append((r["p1"], r["p2"], o1, o2, r["win"]))
    print(f"\n=== a {off}h: {len(fila)} partidos")
    for th in (0.55, 0.58, 0.60, 0.62, 0.64, 0.66):
        n = 0; b = 0.0
        for p1, p2, o1, o2, win in fila:
            for p, o in ((p1, o1), (p2, o2)):
                if o < 1.50 or p < th: continue
                n += 1; b += (o - 1) if ((p == p1 and win == 1) or (p == p2 and win == 0)) else -1
        print(f"  prob>={th:.2f} n={n:4d} ROI={(b/n*100 if n else 0):+.1f}%")
    print("  tramos")
    for a, bb in [(0.50,0.55),(0.55,0.58),(0.58,0.62),(0.62,0.66),(0.66,0.70),(0.70,1.0)]:
        n = 0; b = 0.0
        for p1, p2, o1, o2, win in fila:
            for p, o in ((p1, o1), (p2, o2)):
                if o < 1.50 or not (a <= p < bb): continue
                n += 1; b += (o - 1) if ((p == p1 and win == 1) or (p == p2 and win == 0)) else -1
        print(f"    {a:.2f}-{bb:.2f} n={n:4d} ROI={(b/n*100 if n else 0):+.1f}%")
