import math, pickle, numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import log_loss, brier_score_loss, roc_auc_score
from db import conn
from model import feats, BASE, K

CORTE = "2026-09-16T00:00:00Z"
LN2 = math.log(2)

def elo(r1, r2, win, marg):
    ke = K * (0.5 + marg / 6.0)
    exp = 1 / (1 + 10 ** ((r2 - r1) / 400))
    return r1 + ke * ((1.0 if win else 0.0) - exp), r2 + ke * ((0.0 if win else 1.0) - (1 - exp))

def main():
    with conn() as c:
        rows = c.execute("SELECT * FROM matches WHERE score1 IS NOT NULL AND score2 IS NOT NULL ORDER BY start_date").fetchall()
        ratings = {}
        X, y = [], []
        for i, m in enumerate(rows, 1):
            if m["start_date"] >= CORTE:
                break
            if i % 20000 == 0:
                print("  entreno", i, flush=True)
            r1 = ratings.get(m["p1_id"], BASE); r2 = ratings.get(m["p2_id"], BASE)
            X.append(feats(c, m, r1, r2, ratings))
            win = m["score1"] > m["score2"]
            y.append(1 if win else 0)
            ratings[m["p1_id"]], ratings[m["p2_id"]] = elo(r1, r2, win, abs(m["score1"] - m["score2"]))
        print("train", len(y), "test desde", CORTE, flush=True)
        if len(y) < 5000:
            print("pocos datos de entrenamiento"); return
        sc = StandardScaler().fit(X)
        lr = LogisticRegression(max_iter=3000).fit(sc.transform(X), y)
        del X, y
        p, res, bm = [], [], []
        j = 0
        for m in rows:
            if m["start_date"] < CORTE:
                continue
            j += 1
            if j % 2000 == 0:
                print("  test", j, flush=True)
            r1 = ratings.get(m["p1_id"], BASE); r2 = ratings.get(m["p2_id"], BASE)
            x = np.array([feats(c, m, r1, r2, ratings)]).reshape(1, -1)
            p.append(float(lr.predict_proba(sc.transform(x))[0][1]))
            res.append(1 if m["score1"] > m["score2"] else 0)
            ratings[m["p1_id"]], ratings[m["p2_id"]] = elo(r1, r2, res[-1] == 1, abs(m["score1"] - m["score2"]))
        if not p:
            print("sin test"); return
        p = np.array(p); res = np.array(res)
        print("n test", len(res), flush=True)
        print("logloss modelo", round(log_loss(res, p), 4), flush=True)
        print("logloss ln2   ", round(LN2, 4), flush=True)
        print("brier modelo  ", round(brier_score_loss(res, p), 4), flush=True)
        print("auc           ", round(roc_auc_score(res, p), 4), flush=True)
        print("acierto       ", round(float(((p > 0.5) == (res == 1)).mean()), 4), flush=True)
        print("--- calibracion por decil ---", flush=True)
        orden = np.argsort(p)
        for k in range(10):
            idx = orden[int(k * len(p) / 10):int((k + 1) * len(p) / 10)]
            if len(idx):
                print(k, round(float(p[idx].mean()), 3), round(float(res[idx].mean()), 3), len(idx), flush=True)

if __name__ == "__main__":
    main()
