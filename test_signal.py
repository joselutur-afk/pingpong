from db import conn, init
init()
with conn() as c:
    m = c.execute("SELECT id FROM matches LIMIT 1").fetchone()
    if not m:
        print("No hay partidos. Ejecuta antes el backfill.")
        raise SystemExit(1)
    c.execute("""INSERT INTO signals(match_id,side,p_model,price,edge,created_at)
                 VALUES(?,0,0.61,2.10,0.28,'2026-01-01')""", (m["id"],))
    c.commit()
print("Senal de prueba insertada.")
