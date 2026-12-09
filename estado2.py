from db import conn
c=conn()
print("filtradas:", c.execute("SELECT COUNT(*) FROM signals WHERE edge>0 AND created_at > datetime(\"now\",\"-3 hours\")").fetchone()[0])
