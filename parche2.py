from db import conn
with conn() as c:
    cols = [r[1] for r in c.execute("PRAGMA table_info(signals)")]
    if "price_mercado" not in cols:
        c.execute("ALTER TABLE signals ADD COLUMN price_mercado REAL")
        print("columna creada")
    else:
        print("ya existia")
