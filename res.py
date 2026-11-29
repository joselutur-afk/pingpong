from db import conn
from datetime import datetime, timedelta

P = [
 ("2026-11-29T12:00:00Z", "Dousa T", "Holovatiuk Y"),
 ("2026-11-29T11:30:00Z", "Sobisek M", "Holovatiuk Y"),
 ("2026-11-29T11:00:00Z", "Hruska V sr.", "Barta M"),
 ("2026-11-29T11:00:00Z", "Osvald P", "Kowolowski M"),
 ("2026-11-29T11:30:00Z", "Mecl J jr.", "Simecek J"),
 ("2026-11-29T12:30:00Z", "Wagner R", "Simecek J"),
 ("2026-11-29T12:30:00Z", "Kolenciak I", "Vantuch T"),
 ("2026-11-29T13:00:00Z", "Sedlak M sr.", "Holovatiuk Y"),
 ("2026-11-29T15:00:00Z", "Sobisek M", "Holovatiuk Y"),
 ("2026-11-29T15:00:00Z", "Zurek F", "Kolek D"),
 ("2026-11-29T16:00:00Z", "Holovatiuk Y", "Parhomenko D"),
 ("2026-11-29T15:30:00Z", "Stolfa J", "Vizek M"),
 ("2026-11-29T16:30:00Z", "Sobisek M", "Plachy J"),
 ("2026-11-29T16:30:00Z", "Bruzek P", "Stefek M"),
 ("2026-11-29T16:30:00Z", "Machander D", "Velicka L"),
]
c = conn(); g = p = n = 0
for t, pick, opp in P:
    st = datetime.fromisoformat(t.replace("Z", "+00:00"))
    lo = (st - timedelta(minutes=25)).strftime("%Y-%m-%dT%H:%M:%SZ")
    hi = (st + timedelta(minutes=25)).strftime("%Y-%m-%dT%H:%M:%SZ")
    r = c.execute("""SELECT a.name n1, b.name n2, m.score1 s1, m.score2 s2
                     FROM matches m JOIN players a ON a.id=m.p1_id JOIN players b ON b.id=m.p2_id
                     WHERE m.start_date BETWEEN ? AND ?
                       AND ((a.name LIKE ? AND b.name LIKE ?) OR (a.name LIKE ? AND b.name LIKE ?))""",
                  (lo, hi, f"%{pick}%", f"%{opp}%", f"%{opp}%", f"%{pick}%")).fetchone()
    if not r: print(f"{t[11:16]}  {pick}  ->  SIN ENCONTRAR"); n += 1; continue
    if r["s1"] is None: print(f"{t[11:16]}  {pick} vs {opp}  ->  pendiente"); n += 1; continue
    marca = "GANADA" if (pick.split()[0] in r["n1"] and r["s1"] > r["s2"]) or (pick.split()[0] in r["n2"] and r["s2"] > r["s1"]) else "PERDIDA"
    print(f"{t[11:16]}  {pick} vs {opp}  ->  {r['s1']}-{r['s2']}  {marca}")
    if marca == "GANADA": g += 1
    else: p += 1
print(f"\nganadas {g} / perdidas {p} / sin dato {n}")
