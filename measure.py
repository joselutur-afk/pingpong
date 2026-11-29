import os, sys, time, pickle, unicodedata, re, httpx
from datetime import datetime, timezone
from dotenv import load_dotenv
load_dotenv()
from db import conn
from model import feats, BASE, K

KEY = os.getenv("ODDSPAPI_KEY")
BASEURL = "https://api.oddspapi.io/v4"
from datetime import timedelta as _td
DIA = sys.argv[1]
DIA2 = (datetime.fromisoformat(DIA) + _td(days=1)).date().isoformat()
MIN_ODDS = 1.50

def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z]", "", s.lower())

def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))

sc, lr, ratings = pickle.load(open("bt.pkl", "rb"))
c = conn()

r = httpx.get(f"{BASEURL}/fixtures", params={
    "tournamentId": "36349", "from": DIA, "to": DIA2, "apiKey": KEY}, timeout=40)
print("fixtures HTTP", r.status_code)
if r.status_code != 200:
    print(r.text[:300]); raise SystemExit

fx = r.json()
print("fixtures del dia:", len(fx))
time.sleep(2)

apuestas = []
for f in fx:
    n1f = norm(f.get("participant1ShortName") or f.get("participant1Name") or "")
    n2f = norm(f.get("participant2ShortName") or f.get("participant2Name") or "")
    if not n1f or not n2f:
        continue
    try:
        start = ts(f["startTime"])
    except Exception:
        continue
    lo = (start - _td(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
    hi = (start + _td(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
    cand = c.execute("""SELECT m.id, m.start_date, a.name n1, b.name n2 FROM matches m
                        JOIN players a ON a.id=m.p1_id JOIN players b ON b.id=m.p2_id
                        WHERE m.start_date BETWEEN ? AND ? AND m.score1 IS NOT NULL""",
                     (lo, hi)).fetchall()
    row = None
    for x in cand:
        s1, s2 = norm(x["n1"].split()[0]), norm(x["n2"].split()[0])
        if len(s1) < 3 or len(s2) < 3:
            continue
        if (s1 in n1f and s2 in n2f) or (s2 in n1f and s1 in n2f):
            row = x; break
    if not row:
        continue
    time.sleep(5.2)
    h = httpx.get(f"{BASEURL}/historical-odds",
                  params={"fixtureId": f["fixtureId"], "bookmakers": "stake", "apiKey": KEY}, timeout=40)
    if h.status_code == 429:
        print("429, paro"); break
    if h.status_code != 200:
        continue
    try:
        mk = h.json()["bookmakers"]["stake"]["markets"]["251"]["outcomes"]
        p1 = mk["251"]["players"]["0"]; p2 = mk["252"]["players"]["0"]
        c1 = [s for s in p1 if s.get("createdAt") and ts(s["createdAt"]) < start and s.get("active") is not False]
        c2 = [s for s in p2 if s.get("createdAt") and ts(s["createdAt"]) < start and s.get("active") is not False]
        if not c1 or not c2:
            continue
        o1 = max(c1, key=lambda s: s["createdAt"])["price"]
        o2 = max(c2, key=lambda s: s["createdAt"])["price"]
    except (KeyError, TypeError):
        continue
    m = c.execute("SELECT * FROM matches WHERE id=?", (row["id"],)).fetchone()
    e1 = ratings.get(m["p1_id"], BASE); e2 = ratings.get(m["p2_id"], BASE)
    p = float(lr.predict_proba(sc.transform([feats(c, m, e1, e2)]))[0][1])
    win = 1 if m["score1"] > m["score2"] else 0
    apuestas.append((p, 1 - p, o1, o2, win))
    exp = 1 / (1 + 10 ** ((e2 - e1) / 400))
    ratings[m["p1_id"]] = e1 + K * (win - exp)
    ratings[m["p2_id"]] = e2 + K * ((1 - win) - (1 - exp))

print("partidos con cuota de cierre:", len(apuestas))
for th in (0.03, 0.05, 0.07):
    n = 0; b = 0.0
    for p1, p2, o1, o2, win in apuestas:
        for p, o in ((p1, o1), (p2, o2)):
            if o < MIN_ODDS:
                continue
            if p * o - 1 >= th:
                n += 1
                b += (o - 1) if (p == p1 and win == 1) or (p == p2 and win == 0) else -1
    print(f"edge>={th:.0%}  n={n:4d}  ROI={(b/n*100 if n else 0):+.1f}%")
