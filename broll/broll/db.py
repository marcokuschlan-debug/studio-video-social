"""Archivio locale dei B-roll (SQLite + ricerca full-text FTS5)."""
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "library" / "broll.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS clips (
    id INTEGER PRIMARY KEY,
    source TEXT NOT NULL,            -- local | pexels | drive
    source_id TEXT,                  -- id Pexels o id file Drive
    path TEXT,                       -- percorso locale (se scaricato)
    url TEXT,                        -- link di download / pagina
    duration REAL, width INTEGER, height INTEGER,
    description TEXT,
    emotions TEXT,                   -- JSON list
    moments TEXT,                    -- JSON list
    tags TEXT,                       -- JSON list
    palette TEXT, camera TEXT,
    times_used INTEGER DEFAULT 0,
    rating INTEGER,                  -- 1-5, voto manuale
    added_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(source, source_id)
);
CREATE VIRTUAL TABLE IF NOT EXISTS clips_fts USING fts5(
    description, emotions, moments, tags, content='clips', content_rowid='id'
);
CREATE TRIGGER IF NOT EXISTS clips_ai AFTER INSERT ON clips BEGIN
  INSERT INTO clips_fts(rowid, description, emotions, moments, tags)
  VALUES (new.id, new.description, new.emotions, new.moments, new.tags);
END;
CREATE TRIGGER IF NOT EXISTS clips_au AFTER UPDATE ON clips BEGIN
  INSERT INTO clips_fts(clips_fts, rowid, description, emotions, moments, tags)
  VALUES ('delete', old.id, old.description, old.emotions, old.moments, old.tags);
  INSERT INTO clips_fts(rowid, description, emotions, moments, tags)
  VALUES (new.id, new.description, new.emotions, new.moments, new.tags);
END;
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def upsert(con, clip: dict) -> int:
    for k in ("emotions", "moments", "tags"):
        if isinstance(clip.get(k), list):
            clip[k] = json.dumps(clip[k], ensure_ascii=False)
    cols = ", ".join(clip)
    marks = ", ".join("?" for _ in clip)
    updates = ", ".join(f"{k}=excluded.{k}" for k in clip if k not in ("source", "source_id"))
    cur = con.execute(
        f"INSERT INTO clips ({cols}) VALUES ({marks}) "
        f"ON CONFLICT(source, source_id) DO UPDATE SET {updates} RETURNING id",
        list(clip.values()),
    )
    row = cur.fetchone()
    con.commit()
    return row[0]


def search_text(con, terms: list[str], limit: int = 40) -> list[sqlite3.Row]:
    clean = [t.replace('"', " ").strip() for t in terms if t.strip()]
    if not clean:
        return []
    query = " OR ".join(f'"{t}"' for t in clean)
    return con.execute(
        "SELECT c.* FROM clips_fts f JOIN clips c ON c.id = f.rowid "
        "WHERE clips_fts MATCH ? ORDER BY bm25(clips_fts) LIMIT ?",
        (query, limit),
    ).fetchall()
