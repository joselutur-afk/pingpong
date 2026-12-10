import httpx, sys
from datetime import date, timedelta
from db import conn
from liga_api import partidos_dia

# Uso: python upd.py                      -> de ayer a manana (lo que corre cada 10 min)
#      python upd.py 2026-12-09 2026-12-09 -> rellena resultados de un rango de dias
# Desde ayer y no desde hoy: los partidos de las 23:30 hora espanola acaban pasada la
# medianoche y, si solo se mira "hoy", su resultado no se recogia nunca.
if len(sys.argv) >= 3:
    a, b = date.fromisoformat(sys.argv[1]), date.fromisoformat(sys.argv[2])
else:
    a = date.today() - timedelta(days=1); b = date.today() + timedelta(days=1)
act = 0
with httpx.Client(timeout=30) as cl:
    d = a
    while d <= b:
        with conn() as c:
            for m in partidos_dia(cl, d):
                if m.get("status") != 3: continue
                res = m.get("results") or {}
                s1, s2 = res.get("score_one"), res.get("score_two")
                if s1 is None or s2 is None: continue
                cur = c.execute("UPDATE matches SET score1=?, score2=? WHERE id=?",
                                (s1, s2, m["id"]))
                if cur.rowcount: act += 1
            c.commit()
        d += timedelta(days=1)
print("actualizados", act)
