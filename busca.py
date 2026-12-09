import httpx, re
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"
r=httpx.get("https://stake.com/es/sports/table-tennis", headers={"User-Agent":UA}, timeout=40)
print(r.status_code, len(r.text))
print("next_data:", "__NEXT_DATA__" in r.text)
ids=set(re.findall(r"sr:match:(\d+)", r.text))
print("ids:", len(ids), list(ids)[:5])
