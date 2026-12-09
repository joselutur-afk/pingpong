from db import conn
c = conn()
tot = c.execute("SELECT COUNT(*) FROM signals WHERE id > 124").fetchone()[0]
res = c.execute("""SELECT s.side, s.p_model, s.price, s.price_mercado, s.edge, m.score1, m.score2
                   FROM signals s JOIN matches m ON m.id = s.match_id
                   WHERE s.id > 124 AND m.score1 IS NOT NULL""").fetchall()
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
kc = c.execute("SELECT COUNT(*) FROM candidatos").fetchone()[0]
km = c.execute("SELECT COUNT(*) FROM candidatos WHERE mp IS NOT NULL").fetchone()[0]
print("candidatos", kc, "| con mercado", km)
if km:
    print("p media candidatos", round(c.execute("SELECT AVG(p_model) FROM candidatos WHERE mp IS NOT NULL").fetchone()[0], 3))
    print("mp media candidatos", round(c.execute("SELECT AVG(mp) FROM candidatos WHERE mp IS NOT NULL").fetchone()[0], 3))
