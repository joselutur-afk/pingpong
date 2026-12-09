from datetime import datetime, timezone
from db import conn

def env(k, defecto=None):
    try:
        for line in open(".env", encoding="utf-8"):
            if line.startswith(k + "="):
                return line.strip().split("=", 1)[1]
    except Exception:
        pass
    return defecto

# Mismo punto de corte que informe.py (INFORME_DESDE en .env); los datos anteriores no se borran.
DESDE = datetime.fromisoformat(env("INFORME_DESDE", "2000-01-01T00:00+00:00"))
if DESDE.tzinfo is None:
    DESDE = DESDE.astimezone()
D = DESDE.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
print("contando desde", DESDE.astimezone().strftime("%d/%m/%Y %H:%M"))
c = conn()
tot = c.execute("SELECT COUNT(*) FROM signals WHERE created_at >= ?", (D,)).fetchone()[0]
res = c.execute("""SELECT s.side, s.p_model, s.price, s.price_mercado, s.edge, m.score1, m.score2
                   FROM signals s JOIN matches m ON m.id = s.match_id
                   WHERE s.created_at >= ? AND m.score1 IS NOT NULL""", (D,)).fetchall()
print("senales emitidas", tot, "| resueltas", len(res))
if res:
    g = sum(1 for r in res if ((r["side"] == 0) == (r["score1"] > r["score2"])))
    print("ganadas", g, "perdidas", len(res) - g, "| acierto", round(g / len(res), 3))
    print("p media del modelo", round(sum(r["p_model"] for r in res) / len(res), 3))
    mps = [1 / (r["price_mercado"] * 1.08) for r in res if r["price_mercado"]]
    if mps:
        print("mp media del mercado", round(sum(mps) / len(mps), 3))
    roi = 0.0
    for r in res:
        if (r["side"] == 0) == (r["score1"] > r["score2"]):
            roi += r["price"] * 1.01 - 1
        else:
            roi -= 1
    print("ROI al precio exigido", round(roi / len(res) * 100, 1), "%")
    rm = 0.0
    for r in res:
        if r["price_mercado"]:
            if (r["side"] == 0) == (r["score1"] > r["score2"]):
                rm += r["price_mercado"] - 1
            else:
                rm -= 1
    print("ROI al precio de mercado", round(rm / len(res) * 100, 1), "%")
kc = c.execute("SELECT COUNT(*) FROM candidatos k JOIN matches m ON m.id = k.match_id WHERE m.start_date >= ?", (D,)).fetchone()[0]
km = c.execute("SELECT COUNT(*) FROM candidatos k JOIN matches m ON m.id = k.match_id WHERE m.start_date >= ? AND k.mp IS NOT NULL", (D,)).fetchone()[0]
print("candidatos", kc, "| con mercado", km)
if km:
    print("p media candidatos", round(c.execute("SELECT AVG(k.p_model) FROM candidatos k JOIN matches m ON m.id = k.match_id WHERE m.start_date >= ? AND k.mp IS NOT NULL", (D,)).fetchone()[0], 3))
    print("mp media candidatos", round(c.execute("SELECT AVG(k.mp) FROM candidatos k JOIN matches m ON m.id = k.match_id WHERE m.start_date >= ? AND k.mp IS NOT NULL", (D,)).fetchone()[0], 3))
