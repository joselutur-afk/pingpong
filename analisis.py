import math, sys
import numpy as np
from scipy import stats
from db import conn

def ll(y, p):
    p = min(max(p, 1e-9), 1 - 1e-9)
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))

MIN = int(sys.argv[1] if len(sys.argv) > 1 else 50)

with conn() as c:
    rows = c.execute("""SELECT k.p_model, k.mp0, k.mp, m.score1, m.score2
                        FROM candidatos k JOIN matches m ON m.id = k.match_id
                        WHERE k.side = 0 AND k.mp IS NOT NULL
                          AND m.score1 IS NOT NULL AND m.score2 IS NOT NULL""").fetchall()
print("partidos con mercado y resultado:", len(rows))
if len(rows) < MIN:
    print("muestra corta, vuelve mas tarde")
    sys.exit()

p = np.array([r["p_model"] for r in rows])
mp0 = np.array([r["mp0"] if r["mp0"] is not None else r["mp"] for r in rows])
mpc = np.array([r["mp"] for r in rows])
y = np.array([1 if r["score1"] > r["score2"] else 0 for r in rows])

for etiqueta, mp in (("DECISION", mp0), ("CIERRE", mpc)):
    d = np.array([ll(yi, mi) - ll(yi, pi) for yi, pi, mi in zip(y, p, mp)])
    lm = float(np.mean([ll(yi, pi) for yi, pi in zip(y, p)]))
    lk = float(np.mean([ll(yi, mi) for yi, mi in zip(y, mp)]))
    t = stats.ttest_1samp(d, 0)
    print("[" + etiqueta + "] logloss modelo " + format(lm, ".4f") + " mercado " + format(lk, ".4f") +
          " d " + format(float(d.mean()), "+.5f") + " t " + format(float(t.statistic), "+.3f") +
          " p " + format(float(t.pvalue), ".4f"))
    r = p / mp
    print("  barrido:")
    for th in (1.00, 1.02, 1.04, 1.06, 1.08, 1.10, 1.15):
        s = r > th
        if s.sum() < 10:
            print("  ", th, "n", int(s.sum()), "pocos")
            continue
        tt = stats.ttest_1samp(d[s], 0)
        print("  ", th, "n", int(s.sum()), "d", round(float(d[s].mean()), 5), "p", round(float(tt.pvalue), 4))
