import sqlite3
c=sqlite3.connect("data.db"); c.row_factory=sqlite3.Row
rows=c.execute("select s.p_model p, s.price_mercado pr, s.side, m.score1 s1, m.score2 s2 from signals s join matches m on m.id=s.match_id where s.tipo=1 and m.score1 is not null and s.price_mercado is not null").fetchall()
for t in (0.0,0.10,0.20,0.30,0.40):
    n=g=0; r=0.0
    for x in rows:
        if x["p"]*x["pr"]-1 < t: continue
        win=(x["side"]==0 and x["s1"]>x["s2"]) or (x["side"]==1 and x["s2"]>x["s1"])
        n+=1; g+=win; r += (x["pr"]-1) if win else -1
    print(t, n, g, round(r,2))
