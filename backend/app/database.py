from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

# SQL schema layout:
# - items: records original ingestion document (note text or fetched url)
# - chunks: holds segmented text partitions along with serialized embedding JSON vectors
SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  source_type TEXT NOT NULL CHECK(source_type IN ('note', 'url')),
  source_url TEXT,
  raw_content TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS chunks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  item_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
  position INTEGER NOT NULL,
  content TEXT NOT NULL,
  embedding_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chunks_item_id ON chunks(item_id);
"""


def initialize_database(path: Path) -> None:
    """Prepares target database path directories and runs initialization SQL SCHEMA."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as connection:
        connection.executescript(SCHEMA)


@contextmanager
def connection(path: Path) -> Iterator[sqlite3.Connection]:
    """Context manager yielding a thread-safe connection to the SQLite database.
    
    Enforces foreign keys, configures Row objects to allow key-based indexing, and
    automatically issues database commits when code block exits successfully.
    """
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        yield db
        db.commit()
    finally:
        db.close()

