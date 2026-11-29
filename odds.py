import os, re, unicodedata, httpx
from datetime import datetime, timezone, timedelta
from db import conn

KEY = os.getenv("ODDSPAPI_KEY")
BASE = "https://api.oddspapi.io/v4"
LIGA = "36349"

def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"[^a-z]", "", s.lower())

def surname(name):
    return norm((name or "").split()[0])

def parse_ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))

async def refresh(cl):
    r = await cl.get(f"{BASE}/odds-by-tournaments",
                     params={"tournamentIds": LIGA, "bookmaker": "stake", "apiKey": KEY},
                     timeout=40)
    if r.status_code != 200:
        print("odds", r.status_code, r.text[:150])
        return 0
    now = datetime.now(timezone.utc)
    matched = 0
    with conn() as c:
        for fx in r.json():
            st = (fx.get("bookmakerOdds") or {}).get("stake")
            if not st or st.get("suspended"):
                continue
            m251 = (st.get("markets") or {}).get("251")
            if not m251:
                continue
            try:
                p1 = m251["outcomes"]["251"]["players"]["0"]["price"]
                p2 = m251["outcomes"]["252"]["players"]["0"]["price"]
            except KeyError:
                continue
            try:
                start = parse_ts(fx["startTime"])
            except Exception:
                continue
            if start < now:
                continue
            slug = norm(st.get("bookmakerFixtureId") or "")
            cand = c.execute("""SELECT m.id, a.name n1, b.name n2 FROM matches m
                                JOIN players a ON a.id=m.p1_id JOIN players b ON b.id=m.p2_id
                                WHERE m.start_date BETWEEN ? AND ?""",
                             ((start - timedelta(minutes=20)).isoformat(),
                              (start + timedelta(minutes=20)).isoformat())).fetchall()
            for row in cand:
                s1, s2 = surname(row["n1"]), surname(row["n2"])
                if len(s1) < 3 or len(s2) < 3:
                    continue
                if (s1 in slug and s2 in slug) or (s2 in slug and s1 in slug):
                    c.execute("DELETE FROM odds WHERE match_id=?", (row["id"],))
                    c.execute("INSERT INTO odds(match_id,book,p1,p2,ts) VALUES(?,?,?,?,?)",
                              (row["id"], "stake", p1, p2, now.isoformat()))
                    matched += 1
                    break
        c.commit()
    print("odds ok", matched)
    return matched
