import json
from playwright.sync_api import sync_playwright

URL = "https://stake.com/es/sports/table-tennis/czech-republic/czech-liga-pro"
BASE = "https://stake.com/es/sports/table-tennis/czech-republic/czech-liga-pro/"
Q = ("query Q($sport:String!,$category:String!,$tournament:String!,$limit:Int){"
     "slugTournament(sport:$sport,category:$category,tournament:$tournament){"
     "total:fixtureCount(type:active) fixtureList(type:active,limit:$limit){"
     "extId slug name data{... on SportFixtureDataMatch{startTime}}}}}")
JS = """async ([q,v]) => { const r = await fetch('/_api/v1/graphql',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({query:q,variables:v})}); return await r.text(); }"""

def main():
    with sync_playwright() as p:
        c = p.chromium.launch_persistent_context(r"C:\pingpong\edgeprofile", channel="msedge", headless=False)
        g = c.pages[0] if c.pages else c.new_page()
        g.goto(URL, wait_until="domcontentloaded", timeout=60000)
        g.wait_for_timeout(8000)
        txt = g.evaluate(JS, [Q, {"sport": "table-tennis", "category": "czech-republic", "tournament": "czech-liga-pro", "limit": 50}])
        c.close()
    if not txt.strip().startswith("{"):
        print("no json:", txt[:120].replace(chr(10), " "), flush=True)
        return
    d = json.loads(txt)
    fl = (((d.get("data") or {}).get("slugTournament") or {}).get("fixtureList")) or []
    out = [{"sr": f["extId"].split(":")[-1], "url": BASE + f["slug"], "name": f["name"], "start": (f.get("data") or {}).get("startTime")}
           for f in fl if (f.get("extId") or "").startswith("sr:match:")]
    json.dump(out, open(r"C:\pingpong\api_fixtures.json", "w", encoding="utf-8"))
    print("fixtures", len(out), flush=True)

main()