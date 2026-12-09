from db import conn
c=conn()
print("fantasmas:", c.execute("SELECT COUNT(*) FROM matches WHERE p1_id=p2_id AND start_date > datetime(\"now\")").fetchone()[0])
print("senales 3h:", c.execute("SELECT COUNT(*) FROM signals WHERE created_at > datetime(\"now\", \"-3 hours\")").fetchone()[0])
