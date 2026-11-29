import os, httpx
from dotenv import load_dotenv
load_dotenv()
k = os.getenv("ODDSPAPI_KEY"); B = "https://api.oddspapi.io/v4"
r = httpx.get(f"{B}/fixtures", params={"tournamentId": "36349", "from": "2026-09-15",
              "to": "2026-09-16", "apiKey": k}, timeout=40)
d = r.json()
print("n", len(d))
print("claves", list(d[0].keys()))
print("tiene bookmakerOdds:", "bookmakerOdds" in d[0])
fid = d[0]["fixtureId"]
print("fixture", fid)
h = httpx.get(f"{B}/historical-odds",
              params={"fixtureId": fid, "bookmakers": "stake", "apiKey": k}, timeout=40)
print("hist HTTP", h.status_code)
print(h.text[:700])
