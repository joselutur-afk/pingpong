import asyncio, httpx, sys
from datetime import date, timedelta
from db import conn, init

API = "https://api.league-pro.com/matches"
H = {"User-Agent": "Mozilla/5.0"}

def pname(p):
    n = p.get("short_name_en")
    if not n:
        n = f'{p.get("first_name_en") or ""} {p.get("surname_en") or ""}'.strip()
    return n or str(p["id"])

async def day(client, d: date):
    rows, plist = [], []
    offset = 0
    while True:
        r = await client.get(API, params={
            "date_from": d.isoformat(), "date_to": (d + timedelta(days=1)).isoformat(),
            "limit": 100, "offset": offset}, headers=H, timeout=30)
        r.raise_for_status()
        items = r.json().get("items", [])
        if not items:
            break
        for m in items:
            s1, s2 = m["side_one"], m["side_two"]
            if not s1.get("player") or not s2.get("player"):
                continue
            n1p = pname(s1["player"]).lower(); n2p = pname(s2["player"]).lower()
            if "place" in n1p or "place" in n2p or "final" in n1p or "final" in n2p:
                continue
            res = m.get("results") or {}
            rows.append((
                m["id"], m["start_date"], m["tournament"]["id"], m["tournament"]["name_en"],
                (m.get("place") or {}).get("name_en"), (m.get("stage") or {}).get("name_en"),
                s1["player"]["id"], s2["player"]["id"], res.get("score_one"), res.get("score_two"),
                res.get("duration"), m.get("status"),
                (s1.get("stats") or {}).get("rating_before"), (s2.get("stats") or {}).get("rating_before"),
                (s1.get("stats") or {}).get("delta"), (s2.get("stats") or {}).get("delta")))
            plist.append((s1["player"]["id"], pname(s1["player"])))
            plist.append((s2["player"]["id"], pname(s2["player"])))
        offset += 100
        if offset >= r.json()["pagination"]["total_items"]:
            break
        await asyncio.sleep(0.3)
    with conn() as c:
        c.executemany("""INSERT INTO matches
            (id,start_date,tournament_id,tournament_name,place,stage_name,p1_id,p2_id,
             score1,score2,duration_ms,status,r1_before,r2_before,d1,d2)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET p1_id=CASE WHEN excluded.p1_id IN (SELECT id FROM players WHERE name LIKE '%place%' OR name LIKE '%final%') THEN matches.p1_id ELSE excluded.p1_id END, p2_id=CASE WHEN excluded.p2_id IN (SELECT id FROM players WHERE name LIKE '%place%' OR name LIKE '%final%') THEN matches.p2_id ELSE excluded.p2_id END, start_date=excluded.start_date, status=excluded.status""", rows)
        c.executemany("""INSERT INTO players(id,name) VALUES(?,?)
                         ON CONFLICT(id) DO UPDATE SET name=excluded.name""", plist)
        c.commit()
    print(f"{d} {len(rows)}")

async def main(start: date, end: date):
    init()
    async with httpx.AsyncClient() as cl:
        d = start
        while d <= end:
            try:
                await day(cl, d)
            except Exception as e:
                print("fail", d, e)
            d += timedelta(days=1)

if __name__ == "__main__":
    if len(sys.argv) >= 3:
        a, b = date.fromisoformat(sys.argv[1]), date.fromisoformat(sys.argv[2])
    else:
        a = date.today(); b = a + timedelta(days=1)
    asyncio.run(main(a, b))
