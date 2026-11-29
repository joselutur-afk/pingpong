import os, time, json, httpx
from dotenv import load_dotenv
load_dotenv()
k = os.getenv("ODDSPAPI_KEY")
B = "https://api.oddspapi.io/v4"

time.sleep(2)
r = httpx.get(f"{B}/odds-by-tournaments",
              params={"tournamentIds": "36349", "bookmaker": "stake", "apiKey": k}, timeout=30)
print("HTTP", r.status_code)
open("probe_out.json", "w").write(r.text)
print(r.text[:1500])
if r.status_code == 200:
    d = r.json()
    print("\nfixtures:", len(d))
    if d:
        print("claves fixture:", list(d[0].keys()))
        bo = d[0].get("bookmakerOdds", {})
        print("casas en el primero:", list(bo.keys()))
        if "stake" in bo:
            print("claves stake:", list(bo["stake"].keys()))
