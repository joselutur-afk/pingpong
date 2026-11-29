import os, re, unicodedata, httpx
from datetime import datetime
from dotenv import load_dotenv
load_dotenv(".env")

KEY = os.getenv("ODDSPAPI_KEY")
URL = "https://api.oddspapi.io/v4/odds-by-tournaments"

def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z]", "", s.lower())

def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))

def vivo():
    r = httpx.get(URL, params={"tournamentIds": "36349", "bookmaker": "stake",
                               "apiKey": KEY}, timeout=40)
    if r.status_code == 429: return None
    if r.status_code != 200: return {}
    fx = r.json()
    if not isinstance(fx, list): return {}
    freq = {}
    for f in fx:
        if not isinstance(f, dict): continue
        mk = ((f.get("bookmakerOdds") or {}).get("stake") or {}).get("markets") or {}
        if not isinstance(mk, dict): continue
        for k in mk: freq[k] = freq.get(k, 0) + 1
    if not freq: return {}
    clave = max(freq, key=freq.get)
    out = {}
    for f in fx:
        if not isinstance(f, dict): continue
        st = (f.get("bookmakerOdds") or {}).get("stake") or {}
        if not isinstance(st, dict) or st.get("suspended"): continue
        slug = st.get("bookmakerFixtureId") or ""
        oc = ((st.get("markets") or {}).get(clave) or {}).get("outcomes") or {}
        if not isinstance(oc, dict): continue
        pares = []
        for oid in sorted(oc, key=lambda x: int(x) if str(x).isdigit() else 0):
            pl = ((oc[oid] or {}).get("players") or {}).get("0") or {}
            if not isinstance(pl, dict): continue
            for kk in pl:
                e = pl[kk] if isinstance(pl[kk], dict) else {}
                if e.get("price") and e.get("active", True) is not False:
                    pares.append(float(e["price"]))
        if len(pares) == 2:
            out[(slug, f.get("startTime"))] = (pares[0], pares[1])
    return out
