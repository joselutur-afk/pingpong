import httpx
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"
tok=open("stake.tok").read().strip()
base="https://f3-cdn001.akamaized.net"
rutas=["/api/widgets/v0/matches/sr:match:77361876","/api/widgets/v0/tournaments/sr:tournament:93955","/api/widgets/v0/tournaments/sr:tournament:93955/matches","/api/widgets/v0/tournaments/sr:tournament:93955/schedule","/api/widgets/v0/sports/sr:sport:20/matches","/api/widgets/v0/sports/sr:sport:20/tournaments","/api/widgets/v0/tournaments/93955/matches"]
for r in rutas:
    u=base+r+"?T="+tok
    try:
        h=httpx.get(u, headers={"User-Agent":UA,"Origin":"https://stake.com","Referer":"https://stake.com/"}, timeout=20)
        print(h.status_code, len(h.text), r)
        if h.status_code!=200: print("   ", h.text[:120])
    except Exception as e:
        print("ERR", r, e)
