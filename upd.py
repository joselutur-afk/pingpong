import httpx, sys
from datetime import date, timedelta
from db import conn

# Uso: python upd.py                      -> de ayer a manana (lo que corre cada 10 min)
#      python upd.py 2026-12-09 2026-12-09 -> rellena resultados de un rango de dias
# Desde ayer y no desde hoy: los partidos de las 23:30 hora espanola acaban pasada la
# medianoche y, si solo se mira "hoy", su resultado no se recogia nunca.
API = "https://api.league-pro.com/matches"
H = {"User-Agent": "Mozilla/5.0"}
if len(sys.argv) >= 3:
    a, b = date.fromisoformat(sys.argv[1]), date.fromisoformat(sys.argv[2])
else:
    a = date.today() - timedelta(days=1); b = date.today() + timedelta(days=1)
act = 0
with httpx.Client(headers=H, timeout=30) as cl:
    d = a
    while d <= b:
        offset = 0
        while True:
            r = cl.get(API, params={"date_from": d.isoformat(),
                                    "date_to": (d + timedelta(days=1)).isoformat(),
                                    "limit": 100, "offset": offset})
            r.raise_for_status()
            j = r.json(); items = j.get("items", [])
            if not items: break
            with conn() as c:
                for m in items:
                    if m.get("status") != 3: continue
                    res = m.get("results") or {}
                    s1, s2 = res.get("score_one"), res.get("score_two")
                    if s1 is None or s2 is None: continue
                    cur = c.execute("UPDATE matches SET score1=?, score2=? WHERE id=?",
                                    (s1, s2, m["id"]))
                    if cur.rowcount: act += 1
                c.commit()
            offset += 100
            if offset >= j["pagination"]["total_items"]: break
        d += timedelta(days=1)
print("actualizados", act)
