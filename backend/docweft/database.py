"""SQLite schema and crawl persistence."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3

from .crawler import Page

SCHEMA = """
CREATE TABLE IF NOT EXISTS knowledge_bases (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    source_id TEXT NOT NULL,
    source_url TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS knowledge_base_id_sequence (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    last_id INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS crawls (
    id INTEGER PRIMARY KEY,
    knowledge_base_id INTEGER NOT NULL REFERENCES knowledge_bases(id),
    status TEXT NOT NULL CHECK (status IN ('queued', 'running', 'completed', 'failed', 'interrupted')),
    pages_saved INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS single_active_crawl ON crawls ((1))
    WHERE status IN ('queued', 'running');
CREATE TABLE IF NOT EXISTS pages (
    id INTEGER PRIMARY KEY,
    knowledge_base_id INTEGER NOT NULL REFERENCES knowledge_bases(id),
    url TEXT NOT NULL,
    title TEXT NOT NULL,
    markdown TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (knowledge_base_id, url)
);
CREATE VIRTUAL TABLE IF NOT EXISTS page_search USING fts5(title, markdown);
CREATE TABLE IF NOT EXISTS saved_answers (
    id INTEGER PRIMARY KEY,
    knowledge_base_id INTEGER NOT NULL REFERENCES knowledge_bases(id) ON DELETE CASCADE,
    question TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('answered', 'excerpts', 'insufficient_evidence')),
    answer TEXT,
    sources_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS saved_answers_by_base ON saved_answers (knowledge_base_id, id DESC);
"""


@contextmanager
def connect(path: Path):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys = ON")
        with db:
            yield db
    finally:
        db.close()


def initialize(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as db:
        db.execute("PRAGMA journal_mode = WAL")
        db.executescript(SCHEMA)
        db.execute("""
            INSERT OR IGNORE INTO knowledge_base_id_sequence (singleton, last_id)
            SELECT 1, coalesce(max(id), 0) FROM knowledge_bases
        """)
        fields = {row["name"] for row in db.execute("PRAGMA table_info(knowledge_bases)")}
        if "source_url" not in fields:
            db.execute("ALTER TABLE knowledge_bases ADD COLUMN source_url TEXT")
        db.execute("""
            UPDATE crawls SET status = 'interrupted', finished_at = CURRENT_TIMESTAMP,
                error = 'The API restarted during this crawl. Run it again to continue.'
            WHERE status IN ('queued', 'running')
        """)


def save_page(db: sqlite3.Connection, knowledge_base_id: int, page: Page) -> None:
    row = db.execute("""
        INSERT INTO pages (knowledge_base_id, url, title, markdown) VALUES (?, ?, ?, ?)
        ON CONFLICT (knowledge_base_id, url) DO UPDATE SET
            title = excluded.title, markdown = excluded.markdown, updated_at = CURRENT_TIMESTAMP
        WHERE pages.title != excluded.title OR pages.markdown != excluded.markdown
        RETURNING id
    """, (knowledge_base_id, page.url, page.title, page.markdown)).fetchone()
    if row:
        db.execute("DELETE FROM page_search WHERE rowid = ?", (row["id"],))
        db.execute("INSERT INTO page_search (rowid, title, markdown) VALUES (?, ?, ?)",
                   (row["id"], page.title, page.markdown))
