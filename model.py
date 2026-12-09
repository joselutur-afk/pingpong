import math, pickle, re, numpy as np
from datetime import datetime, timedelta
from db import conn

FEATS = ["elo_diff", "hour_sin", "hour_cos", "div", "rest_diff", "n24_diff",
         "h2h_decay", "h2h_margin", "h2h_n", "form_adj_diff", "div_wr_diff", "after_loss_diff"]
K = 20.0
BASE = 1000.0

def divnum(name):
    mm = re.search(r"A(\d+)", name or "")
    return int(mm.group(1)) if mm else 0

def _dt(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))

def _fmt(d):
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")

def rest_h(c, pid, ts):
    r = c.execute("""SELECT MAX(start_date) t FROM matches
                     WHERE (p1_id=? OR p2_id=?) AND start_date < ?""", (pid, pid, ts)).fetchone()
    if not r or not r["t"]: return 72.0
    h = (_dt(ts) - _dt(r["t"])).total_seconds() / 3600.0
    return min(max(h, 0.0), 72.0)

def n24(c, pid, ts):
    lim = _fmt(_dt(ts) - timedelta(hours=24))
    return c.execute("""SELECT COUNT(*) n FROM matches WHERE (p1_id=? OR p2_id=?)
                        AND start_date < ? AND start_date > ?""", (pid, pid, ts, lim)).fetchone()["n"]

def h2h_pack(c, a, b, ts):
    lim = _fmt(_dt(ts) - timedelta(days=547))
    rows = c.execute("""SELECT start_date, p1_id, score1, score2 FROM matches
                        WHERE ((p1_id=? AND p2_id=?) OR (p1_id=? AND p2_id=?))
                        AND score1 IS NOT NULL AND start_date < ? AND start_date > ?""",
                     (a, b, b, a, ts, lim)).fetchall()
    if not rows: return 0.5, 0.0, 0.0
    wsum = nsum = msum = 0.0
    for r in rows:
        days = max((_dt(ts) - _dt(r["start_date"])).total_seconds() / 86400.0, 0.0)
        w = 0.5 ** (days / 120.0)
        win = 1.0 if ((r["p1_id"] == a) == (r["score1"] > r["score2"])) else 0.0
        marg = (r["score1"] - r["score2"]) if r["p1_id"] == a else (r["score2"] - r["score1"])
        wsum += w * win; nsum += w; msum += w * marg
    return (wsum + 1.25) / (nsum + 2.5), msum / (nsum + 1.5), math.log1p(len(rows))

def form_adj(c, pid, ts, ratings=None):
    rows = c.execute("""SELECT h.score1 s1, h.score2 s2, h.p1_id p1, h.p2_id p2,
                               COALESCE(pa.rating,1000) r1, COALESCE(pb.rating,1000) r2
                        FROM matches h JOIN players pa ON pa.id=h.p1_id
                                       JOIN players pb ON pb.id=h.p2_id
                        WHERE (h.p1_id=? OR h.p2_id=?) AND h.start_date < ?
                          AND h.score1 IS NOT NULL
                        ORDER BY h.start_date DESC LIMIT 10""", (pid, pid, ts)).fetchall()
    if not rows: return 0.0
    s = 0.0
    for r in rows:
        if ratings is not None:
            own = ratings.get(r["p1"], BASE); opp = ratings.get(r["p2"], BASE)
            if r["p1"] != pid:
                own, opp = opp, own
        else:
            own, opp = (r["r1"], r["r2"]) if r["p1"] == pid else (r["r2"], r["r1"])
        exp = 1 / (1 + 10 ** ((opp - own) / 400))
        win = 1.0 if ((r["p1"] == pid) == (r["s1"] > r["s2"])) else 0.0
        s += win - exp
    return s / len(rows)

def div_wr(c, pid, div, ts):
    r = c.execute("""SELECT SUM((p1_id=? AND score1>score2) OR (p2_id=? AND score2>score1)) w,
                            COUNT(*) n FROM matches
                     WHERE (p1_id=? OR p2_id=?) AND start_date < ? AND score1 IS NOT NULL
                       AND tournament_name LIKE ?""", (pid, pid, pid, pid, ts, f"%A{div}.%")).fetchone()
    w, n = (r["w"] or 0), (r["n"] or 0)
    return (w + 2.0) / (n + 4.0)

def after_loss(c, pid, ts):
    rows = c.execute("""SELECT score1 s1, score2 s2, p1_id p1 FROM matches
                        WHERE (p1_id=? OR p2_id=?) AND start_date < ? AND score1 IS NOT NULL
                        ORDER BY start_date DESC LIMIT 30""", (pid, pid, ts)).fetchall()
    w = n = 0
    for i in range(len(rows) - 1):
        prev = rows[i + 1]
        if (prev["p1"] == pid) == (prev["s1"] > prev["s2"]): continue
        n += 1
        if (rows[i]["p1"] == pid) == (rows[i]["s1"] > rows[i]["s2"]): w += 1
    return (w + 1.5) / (n + 4.0)

def feats(c, m, e1, e2, ratings=None):
    ts = m["start_date"]
    dt = _dt(ts)
    d = divnum(m["tournament_name"])
    hd, hm, hn = h2h_pack(c, m["p1_id"], m["p2_id"], ts)
    return [
        (e1 - e2) / 100,
        math.sin(2 * math.pi * dt.hour / 24),
        math.cos(2 * math.pi * dt.hour / 24),
        d / 1000.0,
        rest_h(c, m["p1_id"], ts) - rest_h(c, m["p2_id"], ts),
        float(n24(c, m["p1_id"], ts) - n24(c, m["p2_id"], ts)),
        hd, hm, hn,
        form_adj(c, m["p1_id"], ts, ratings) - form_adj(c, m["p2_id"], ts, ratings),
        div_wr(c, m["p1_id"], d, ts) - div_wr(c, m["p2_id"], d, ts),
        after_loss(c, m["p1_id"], ts) - after_loss(c, m["p2_id"], ts),
    ]

def dataset(c):
    c.execute("CREATE INDEX IF NOT EXISTS ix_m_p1s ON matches(p1_id, start_date)")
    c.execute("CREATE INDEX IF NOT EXISTS ix_m_p2s ON matches(p2_id, start_date)")
    ratings = {}
    X, y = [], []
    rows = c.execute("""SELECT * FROM matches WHERE score1 IS NOT NULL AND score2 IS NOT NULL
                        ORDER BY start_date""").fetchall()
    tot = len(rows)
    for i, m in enumerate(rows, 1):
        if i % 5000 == 0:
            print("  procesados", i, "de", tot, flush=True)
        r1 = ratings.get(m["p1_id"], BASE)
        r2 = ratings.get(m["p2_id"], BASE)
        X.append(feats(c, m, r1, r2, ratings))
        win = m["score1"] > m["score2"]
        y.append(1 if win else 0)
        marg = abs(m["score1"] - m["score2"])
        ke = K * (0.5 + marg / 6.0)
        exp = 1 / (1 + 10 ** ((r2 - r1) / 400))
        ratings[m["p1_id"]] = r1 + ke * ((1.0 if win else 0.0) - exp)
        ratings[m["p2_id"]] = r2 + ke * ((0.0 if win else 1.0) - (1 - exp))
    return np.array(X), np.array(y), ratings

def train():
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    with conn() as c:
        X, y, ratings = dataset(c)
        if len(y) == 0:
            print("sin datos con marcador"); return
        print("muestras", len(y), "base", round(float(y.mean()), 3))
        sc = StandardScaler().fit(X)
        lr = LogisticRegression(max_iter=3000).fit(sc.transform(X), y)
        with open("model.pkl", "wb") as f:
            pickle.dump((sc, lr), f)
        c.executemany("UPDATE players SET rating=? WHERE id=?",
                      [(v, k) for k, v in ratings.items()])
        c.commit()
    print("coef", dict(zip(FEATS, lr.coef_[0].round(3))))

def cur(c, pid):
    r = c.execute("SELECT rating FROM players WHERE id=?", (pid,)).fetchone()
    return (r["rating"] if r and r["rating"] is not None else BASE)

def predict(c, m, ratings=None):
    obj = pickle.load(open("model.pkl", "rb"))
    sc, lr = obj[0], obj[1]
    x = np.array([feats(c, m, _e(c, m["p1_id"], ratings), _e(c, m["p2_id"], ratings), ratings)]).reshape(1, -1)
    p = float(lr.predict_proba(sc.transform(x))[0][1])
    if len(obj) > 2 and obj[2] is not None:
        p = float(obj[2].predict([p])[0])
    return p


def save_data():
    with conn() as c:
        X, y, ratings = dataset(c)
    pickle.dump((X, y), open("data.pkl", "wb"))
    print("guardado", len(y))

def calibrate():
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.isotonic import IsotonicRegression
    from sklearn.metrics import log_loss
    X, y = pickle.load(open("data.pkl", "rb"))
    n = len(y); a = int(n * 0.8); b = int(n * 0.9)
    sc = StandardScaler().fit(X[:a])
    lr = LogisticRegression(max_iter=3000).fit(sc.transform(X[:a]), y[:a])
    pc = lr.predict_proba(sc.transform(X[a:b]))[:, 1]
    iso = IsotonicRegression(out_of_bounds="clip").fit(pc, y[a:b])
    pt = lr.predict_proba(sc.transform(X[b:]))[:, 1]
    print("logloss crudo   ", round(log_loss(y[b:], pt), 4))
    print("logloss calibrado", round(log_loss(y[b:], iso.predict(pt)), 4))
    pickle.dump((sc, lr, iso), open("model.pkl", "wb"))
    print("calibracion guardada")


def _e(c, pid, ratings):
    return cur(c, pid) if ratings is None else ratings.get(pid, BASE)
