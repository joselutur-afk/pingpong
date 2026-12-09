import httpx
H = {"User-Agent": "Mozilla/5.0"}
IDS = {324892, 324893, 324937, 324988, 324989, 325028, 325029}
off = 0
found = {}
tot = 0
while True:
    r = httpx.get("https://api.league-pro.com/matches",
                  params={"date_from": "2026-12-02", "date_to": "2026-12-03",
                          "limit": 100, "offset": off}, headers=H, timeout=30)
    j = r.json()
    its = j.get("items", [])
    tot = j["pagination"]["total_items"]
    if not its:
        break
    for m in its:
        if m["id"] in IDS:
            found[m["id"]] = (m.get("status"), m.get("results"))
    off += 100
    if off >= tot:
        break
print("total", tot, "encontrados", found)
