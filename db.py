import os, sqlite3, contextlib
from dotenv import load_dotenv

load_dotenv()
DB = os.getenv("DB_URL", "sqlite:///data.db").split("///")[1]

SCHEMA = """
CREATE TABLE IF NOT EXISTS players(
  id INTEGER PRIMARY KEY, name TEXT, rating REAL, matches INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS matches(
  id INTEGER PRIMARY KEY, start_date TEXT, tournament_id INT, tournament_name TEXT,
  place TEXT, stage_name TEXT, p1_id INT, p2_id INT, score1 INT, score2 INT,
  duration_ms INT, status INT, r1_before REAL, r2_before REAL, d1 REAL, d2 REAL,
  ingested_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS idx_m_start ON matches(start_date);
CREATE INDEX IF NOT EXISTS idx_m_players ON matches(p1_id, p2_id);
CREATE INDEX IF NOT EXISTS ix_m_p1s ON matches(p1_id, start_date);
CREATE INDEX IF NOT EXISTS ix_m_p2s ON matches(p2_id, start_date);
CREATE TABLE IF NOT EXISTS odds(
  match_id INT, book TEXT, p1 REAL, p2 REAL, ts TEXT);
CREATE INDEX IF NOT EXISTS idx_o_match ON odds(match_id);
CREATE TABLE IF NOT EXISTS signals(
  id INTEGER PRIMARY KEY AUTOINCREMENT, match_id INT, side INT, p_model REAL,
  price REAL, edge REAL, created_at TEXT, sent INT DEFAULT 0,
  price_mercado REAL, tipo INT DEFAULT 0);
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS stake_ids(
  match_id INTEGER PRIMARY KEY, sr_id TEXT, visto TEXT, url TEXT);
CREATE TABLE IF NOT EXISTS candidatos(
  match_id INT, side INT, p_model REAL, mp REAL, paso INT, ts TEXT, mp0 REAL, mpv REAL,
  PRIMARY KEY(match_id, side));
"""

# Columnas añadidas despues de crear la tabla: CREATE TABLE IF NOT EXISTS no
# las agrega a una base antigua, asi que init() las añade si faltan.
MIGRACIONES = [
    ("signals", "price_mercado", "REAL"),
    ("signals", "tipo", "INT DEFAULT 0"),
    ("stake_ids", "url", "TEXT"),
    ("candidatos", "mp0", "REAL"),
    ("candidatos", "mpv", "REAL"),  # precio en vivo; mp queda como ultimo precio prepartido
    ("signals", "resultado_env", "INT"),  # 1 = ya se aviso del resultado por Telegram
    ("signals", "cuota_est", "REAL"),  # cuota real estimada: price_mercado corregida por margen (margen.py)
    ("signals", "edge_est", "REAL"),   # edge con cuota_est; edge sigue siendo el de 1/mp sin corregir
    # Cuota real de una casa espanola (precio_casa.py), solo registro: no decide nada.
    ("signals", "price_casa", "REAL"),
    ("signals", "casa", "TEXT"),
    ("signals", "cuota_cambiada_en", "TEXT"),
    ("signals", "edad_cuota_min", "REAL"),
    ("signals", "edge_real", "REAL"),  # p_model * price_casa - 1
    ("signals", "casa_http", "INT"),   # codigo http de oddspapi (0 = fallo de red)
    ("candidatos", "fixture_id", "TEXT"),  # fixtureId de oddspapi, cuando se resuelve por nombres
]

def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA busy_timeout=15000")
    c.execute("PRAGMA journal_mode=WAL")
    return c

def init():
    with contextlib.closing(conn()) as c:
        c.executescript(SCHEMA)
        for tabla, col, tipo in MIGRACIONES:
            if col not in [r[1] for r in c.execute(f"PRAGMA table_info({tabla})")]:
                c.execute(f"ALTER TABLE {tabla} ADD COLUMN {col} {tipo}")
                if (tabla, col) == ("signals", "resultado_env"):
                    # Al estrenar el aviso de resultados, las senales que ya tienen resultado se dan
                    # por avisadas: si no, el bot enviaria cientos de mensajes de golpe.
                    c.execute("""UPDATE signals SET resultado_env=1 WHERE match_id IN
                                 (SELECT id FROM matches WHERE score1 IS NOT NULL AND score2 IS NOT NULL)""")
        c.commit()

