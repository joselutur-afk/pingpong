import numpy as np
from db import conn
from model import feats, BASE, K
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import log_loss

CUT = "2026-06-01"

def run():
    c = conn()
    rows = c.execute("""SELECT * FROM matches WHERE score1 IS NOT NULL AND score2 IS NOT NULL
                        ORDER BY start_date""").fetchall()
    tr = [m for m in rows if m["start_date"] < CUT]
    te = [m for m in rows if m["start_date"] >= CUT]
    print("train", len(tr), "test", len(te))

    ratings = {}
    X, y = [], []
    for m in tr:
        r1 = ratings.get(m["p1_id"], BASE); r2 = ratings.get(m["p2_id"], BASE)
        X.append(feats(c, m, r1, r2))
        w = m["score1"] > m["score2"]
        y.append(1 if w else 0)
        exp = 1 / (1 + 10 ** ((r2 - r1) / 400))
        ratings[m["p1_id"]] = r1 + K * ((1.0 if w else 0.0) - exp)
        ratings[m["p2_id"]] = r2 + K * ((0.0 if w else 1.0) - (1 - exp))

    sc = StandardScaler().fit(X)
    lr = LogisticRegression(max_iter=2000).fit(sc.transform(X), y)
    import pickle
    pickle.dump((sc, lr, ratings), open("bt.pkl", "wb"))

    probs, outs = [], []
    for m in te:
        r1 = ratings.get(m["p1_id"], BASE); r2 = ratings.get(m["p2_id"], BASE)
        p = float(lr.predict_proba(sc.transform([feats(c, m, r1, r2)]))[0][1])
        w = m["score1"] > m["score2"]
        probs.append(p); outs.append(1 if w else 0)
        exp = 1 / (1 + 10 ** ((r2 - r1) / 400))
        ratings[m["p1_id"]] = r1 + K * ((1.0 if w else 0.0) - exp)
        ratings[m["p2_id"]] = r2 + K * ((0.0 if w else 1.0) - (1 - exp))

    probs, outs = np.array(probs), np.array(outs)
    print("logloss", round(log_loss(outs, probs), 4))
    print("\ncalibracion (prob dicha -> acierto real):")
    for lo in np.arange(0.50, 0.80, 0.05):
        m = (probs >= lo) & (probs < lo + 0.05)
        if m.sum() >= 20:
            print(f"  {lo:.2f}-{lo+0.05:.2f}  n={m.sum():5d}  real={outs[m].mean():.3f}")
    print("\nsolo picks con prob >= 0.55:")
    for th in (0.55, 0.60, 0.65):
        sel = probs >= th
        if sel.sum() >= 10:
            print(f"  >={th}  n={sel.sum():4d}  acierto={outs[sel].mean():.3f}")
    print("\nreves: picks del lado contrario (prob <= 0.45)")
    sel = probs <= 0.45
    if sel.sum() >= 10:
        print(f"  n={sel.sum()}  acierto={(1-outs[sel]).mean():.3f}")

if __name__ == "__main__":
    run()
