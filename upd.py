import httpx
from datetime import date, timedelta
from db import conn

API = "https://api.league-pro.com/matches"
H = {"User-Agent": "Mozilla/5.0"}
d = date.today(); offset = 0; act = 0
with httpx.Client(headers=H, timeout=30) as cl:
    while True:
        r = cl.get(API, params={"date_from": d.isoformat(),
                                "date_to": (d + timedelta(days=1)).isoformat(),
                                "limit": 100, "offset": offset})
        r.raise_for_status()
        j = r.json(); items = j.get("items", [])
        if not items: break
        with conn() as c:
            for m in items:
                if m.get("status") != 3: continue
                res = m.get("results") or {}
                s1, s2 = res.get("score_one"), res.get("score_two")
                if s1 is None or s2 is None: continue
                cur = c.execute("UPDATE matches SET score1=?, score2=? WHERE id=?",
                                (s1, s2, m["id"]))
                if cur.rowcount: act += 1
            c.commit()
        offset += 100
        if offset >= j["pagination"]["total_items"]: break
print("actualizados", act)
