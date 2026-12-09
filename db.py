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
CREATE TABLE IF NOT EXISTS odds(
  match_id INT, book TEXT, p1 REAL, p2 REAL, ts TEXT);
CREATE INDEX IF NOT EXISTS idx_o_match ON odds(match_id);
CREATE TABLE IF NOT EXISTS signals(
  id INTEGER PRIMARY KEY AUTOINCREMENT, match_id INT, side INT, p_model REAL,
  price REAL, edge REAL, created_at TEXT, sent INT DEFAULT 0);
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
"""

def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA busy_timeout=15000")
    c.execute("PRAGMA journal_mode=WAL")
    return c

def init():
    with contextlib.closing(conn()) as c:
        c.executescript(SCHEMA)
        c.commit()

