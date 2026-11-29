import os, sys, time, pickle, unicodedata, re, httpx
from datetime import datetime, timedelta as _td
from dotenv import load_dotenv
load_dotenv(".env")
from db import conn
from model import feats, BASE, K

KEY = os.getenv("ODDSPAPI_KEY"); B = "https://api.oddspapi.io/v4"
DIA = sys.argv[1]
DIA2 = (datetime.fromisoformat(DIA) + _td(days=1)).date().isoformat()
MIN_ODDS = 1.50
OFFSETS = (3, 2, 1, 0.5)

def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z]", "", s.lower())

def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))

sc, lr, ratings = pickle.load(open("bt.pkl", "rb"))
c = conn()
r = httpx.get(f"{B}/fixtures", params={"tournamentId": "36349", "from": DIA, "to": DIA2, "apiKey": KEY}, timeout=40)
print("HTTP", r.status_code)
if r.status_code != 200:
    print(r.text[:200]); raise SystemExit
fx = r.json(); print("fixtures", len(fx)); time.sleep(2)

res = {}
for f in fx:
    n1f = norm(f.get("participant1ShortName") or f.get("participant1Name") or "")
    n2f = norm(f.get("participant2ShortName") or f.get("participant2Name") or "")
    if not n1f or not n2f:
        continue
    start = ts(f["startTime"])
    lo = (start - _td(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
    hi = (start + _td(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
    cand = c.execute("""SELECT m.id, a.name n1, b.name n2 FROM matches m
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
    h = httpx.get(f"{B}/historical-odds", params={"fixtureId": f["fixtureId"],
                  "bookmakers": "stake", "apiKey": KEY}, timeout=40)
    if h.status_code == 429:
        print("429, paro"); break
    if h.status_code != 200:
        continue
    try:
        mk = h.json()["bookmakers"]["stake"]["markets"]["251"]["outcomes"]
        a1 = [s for s in mk["251"]["players"]["0"] if s.get("createdAt") and s.get("active") is not False]
        a2 = [s for s in mk["252"]["players"]["0"] if s.get("createdAt") and s.get("active") is not False]
        if not a1 or not a2:
            continue
    except (KeyError, TypeError):
        continue
    m = c.execute("SELECT * FROM matches WHERE id=?", (row["id"],)).fetchone()
    e1 = ratings.get(m["p1_id"], BASE); e2 = ratings.get(m["p2_id"], BASE)
    p = float(lr.predict_proba(sc.transform([feats(c, m, e1, e2)]))[0][1])
    win = 1 if m["score1"] > m["score2"] else 0
    for off in OFFSETS:
        corte = start - _td(hours=off)
        b1 = [s for s in a1 if ts(s["createdAt"]) < corte]
        b2 = [s for s in a2 if ts(s["createdAt"]) < corte]
        if not b1 or not b2:
            continue
        res.setdefault(off, []).append((
            p, 1 - p,
            max(b1, key=lambda s: s["createdAt"])["price"],
            max(b2, key=lambda s: s["createdAt"])["price"], win))
    exp = 1 / (1 + 10 ** ((e2 - e1) / 400))
    ratings[m["p1_id"]] = e1 + K * (win - exp)
    ratings[m["p2_id"]] = e2 + K * ((1 - win) - (1 - exp))

for off in OFFSETS:
    fila = res.get(off, [])
    print(f"\n--- a {off} h: {len(fila)} partidos")
    for th in (0.03, 0.05, 0.07):
        n = 0; b = 0.0
        for p1, p2, o1, o2, win in fila:
            for p, o in ((p1, o1), (p2, o2)):
                if o < MIN_ODDS:
                    continue
                if p * o - 1 >= th:
                    n += 1
                    b += (o - 1) if ((p == p1 and win == 1) or (p == p2 and win == 0)) else -1
        print(f"  th={th:.0%} n={n:4d} ROI={(b/n*100 if n else 0):+.1f}%")
