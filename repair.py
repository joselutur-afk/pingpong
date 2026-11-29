import httpx
from datetime import date, timedelta
from db import conn

API = "https://api.league-pro.com/matches"; H = {"User-Agent": "Mozilla/5.0"}
d = date.today(); off = 0; fix = 0; tba = 0
with httpx.Client(headers=H, timeout=30) as cl:
    while True:
        r = cl.get(API, params={"date_from": d.isoformat(),
                                "date_to": (d + timedelta(days=1)).isoformat(),
                                "limit": 100, "offset": off})
        r.raise_for_status(); j = r.json(); items = j.get("items", [])
        if not items: break
        with conn() as c:
            for m in items:
                o1 = m.get("side_one") or {}; o2 = m.get("side_two") or {}
                s1, s2 = o1.get("player"), o2.get("player")
                if not s1 or not s2 or o1.get("is_tba") or o2.get("is_tba"):
                    tba += 1; continue
                row = c.execute("SELECT p1_id,p2_id FROM matches WHERE id=?", (m["id"],)).fetchone()
                if not row or row["p1_id"] != row["p2_id"]: continue
                c.execute("UPDATE matches SET p1_id=?, p2_id=? WHERE id=?", (s1["id"], s2["id"], m["id"]))
                for p in (s1, s2):
                    n = p.get("short_name_en") or f'{p.get("first_name_en") or ""} {p.get("surname_en") or ""}'.strip()
                    c.execute("""INSERT INTO players(id,name) VALUES(?,?)
                                 ON CONFLICT(id) DO UPDATE SET name=excluded.name""", (p["id"], n))
                fix += 1
            c.commit()
        off += 100
        if off >= j["pagination"]["total_items"]: break
print("reparados", fix, "sin resolver aun", tba)
