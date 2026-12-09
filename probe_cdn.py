import httpx
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"
tok=open("stake.tok").read().strip()
base="https://f3-cdn001.akamaized.net"
rutas=["/api/widgets/v0/sports/table-tennis/matches","/api/widgets/v0/sports/25/matches","/api/widgets/v0/tournaments/sr:tournament:36349/matches","/api/widgets/v0/tournaments/36349/matches","/api/widgets/v0/sports/25/tournaments/sr:tournament:36349/matches","/api/widgets/v0/matches","/api/widgets/v0/schedule/table-tennis"]
for r in rutas:
    u=base+r+"?T="+tok
    try:
        h=httpx.get(u, headers={"User-Agent":UA,"Origin":"https://stake.com","Referer":"https://stake.com/"}, timeout=20)
        print(h.status_code, len(h.text), r)
    except Exception as e:
        print("ERR", r, e)
