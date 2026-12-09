import httpx, re, unicodedata
from datetime import datetime
from dotenv import load_dotenv
from stoken import leer_token
load_dotenv(".env")

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36")
BASE = ("https://f3-cdn001.akamaized.net/api/widgets/v0/matches/sr:match:{}"
        "/market-probability-history?bookmaker_id=sr%3Abook%3A23712&T={}")
MERCADO = "sr:market:186"

def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z]", "", s.lower())

def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))

def token():
    return leer_token()

def sr_id(fixture_id):
    s = fixture_id[2:] if fixture_id.startswith("id") else fixture_id
    return s[2:][6:]

def estado(srid):
    r = httpx.get(BASE.format(srid, token()),
                  headers={"User-Agent": UA, "Accept": "application/json",
                           "Origin": "https://stake.com", "Referer": "https://stake.com/"},
                  timeout=20)
    if r.status_code == 403:
        return "caducado"
    if r.status_code != 200:
        return None
    j = r.json()
    for h in (j.get("data") or {}).get("market_probability_histories") or []:
        if h.get("market_id") != MERCADO:
            continue
        snaps = [s for s in (h.get("probability_snapshots") or []) if s.get("updated_at")]
        if not snaps:
            return None
        ult = max(snaps, key=lambda s: s["updated_at"])
        pr = {o["outcome_id"]: o["probability"] for o in (ult.get("outcome_probabilities") or [])}
        if "4" not in pr or "5" not in pr:
            return None
        return {"disponible": bool(ult.get("is_available")), "p1": pr["4"], "p2": pr["5"]}
    return None

if __name__ == "__main__":
    import sys
    print(estado(sys.argv[1]))


import time
_cache = {}

def estado_cache(srid, ttl=30):
    t, v = _cache.get(srid, (0.0, None))
    if time.time() - t < ttl:
        return v
    v = estado(srid)
    _cache[srid] = (time.time(), v)
    return v
