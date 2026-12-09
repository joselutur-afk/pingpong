import httpx, collections
H = {"User-Agent": "Mozilla/5.0"}
off = 0
cnt = collections.Counter()
while True:
    r = httpx.get("https://api.league-pro.com/matches",
                  params={"date_from": "2026-12-02", "date_to": "2026-12-03",
                          "limit": 100, "offset": off}, headers=H, timeout=30)
    j = r.json(); its = j.get("items", [])
    if not its: break
    for m in its:
        cnt[m.get("status")] += 1
    off += 100
    if off >= j["pagination"]["total_items"]: break
print("estados", dict(cnt))
