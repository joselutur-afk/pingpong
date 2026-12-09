from curl_cffi import requests as cr
for f in ["tournament_36349", "stats_tournament_36349", "sport_1", "matches_36349"]:
    try:
        r = cr.get("https://lmt.fn.sportradar.com/common/es/Etc:UTC/gismo/" + f, impersonate="chrome", timeout=20)
        print(f, r.status_code, len(r.text), r.text[:100])
    except Exception as e:
        print(f, "err", type(e).__name__)
