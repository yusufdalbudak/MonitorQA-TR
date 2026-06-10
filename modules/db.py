"""SQLite database layer for MonitorQA TR."""

from __future__ import annotations

import shutil
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DB_PATH = DATA_DIR / "monitorqa.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS brand_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    brand_name TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    sector TEXT,
    country_focus TEXT DEFAULT 'Türkiye',
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now')),
    notes TEXT
);

CREATE TABLE IF NOT EXISTS brand_keywords (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    brand_id INTEGER NOT NULL,
    keyword TEXT NOT NULL,
    keyword_type TEXT NOT NULL CHECK(keyword_type IN (
        'include', 'exclude', 'exception', 'competitor', 'risk', 'category'
    )),
    category_name TEXT,
    weight INTEGER DEFAULT 1,
    is_active INTEGER DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (brand_id) REFERENCES brand_profiles(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS imported_batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    brand_id INTEGER NOT NULL,
    source_name TEXT NOT NULL,
    file_name TEXT,
    import_type TEXT NOT NULL,
    imported_at TEXT DEFAULT (datetime('now')),
    row_count INTEGER DEFAULT 0,
    notes TEXT,
    FOREIGN KEY (brand_id) REFERENCES brand_profiles(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS mentions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id INTEGER,
    brand_id INTEGER NOT NULL,
    source_platform TEXT,
    source_type TEXT DEFAULT 'unknown',
    title TEXT,
    content TEXT,
    original_content TEXT,
    normalized_content TEXT,
    url TEXT,
    canonical_url TEXT,
    author TEXT,
    published_at TEXT,
    collected_at TEXT DEFAULT (datetime('now')),
    language TEXT,
    country_hint TEXT,
    engagement_count INTEGER DEFAULT 0,
    reach INTEGER DEFAULT 0,
    talkwalker_sentiment TEXT,
    local_sentiment TEXT,
    final_sentiment TEXT,
    sentiment_confidence REAL DEFAULT 0,
    matched_include_keywords TEXT,
    matched_exclude_keywords TEXT,
    matched_exception_keywords TEXT,
    matched_risk_keywords TEXT,
    relevance_score REAL DEFAULT 0,
    crisis_score REAL DEFAULT 0,
    topic_category TEXT DEFAULT 'Diğer',
    duplicate_cluster_id TEXT,
    review_status TEXT DEFAULT 'new',
    analyst_note TEXT,
    FOREIGN KEY (batch_id) REFERENCES imported_batches(id) ON DELETE SET NULL,
    FOREIGN KEY (brand_id) REFERENCES brand_profiles(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS exclusion_tests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    brand_id INTEGER NOT NULL,
    query_text TEXT,
    tested_at TEXT DEFAULT (datetime('now')),
    total_mentions INTEGER DEFAULT 0,
    excluded_count INTEGER DEFAULT 0,
    high_risk_excluded_count INTEGER DEFAULT 0,
    medium_risk_excluded_count INTEGER DEFAULT 0,
    low_risk_excluded_count INTEGER DEFAULT 0,
    notes TEXT,
    FOREIGN KEY (brand_id) REFERENCES brand_profiles(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    brand_id INTEGER NOT NULL,
    report_period_start TEXT,
    report_period_end TEXT,
    report_type TEXT DEFAULT 'weekly',
    created_at TEXT DEFAULT (datetime('now')),
    summary_text TEXT,
    export_docx_path TEXT,
    export_xlsx_path TEXT,
    export_html_path TEXT,
    FOREIGN KEY (brand_id) REFERENCES brand_profiles(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE INDEX IF NOT EXISTS idx_mentions_brand_published ON mentions(brand_id, published_at);
CREATE INDEX IF NOT EXISTS idx_mentions_review_status ON mentions(review_status);
CREATE INDEX IF NOT EXISTS idx_mentions_duplicate_cluster ON mentions(duplicate_cluster_id);
CREATE INDEX IF NOT EXISTS idx_brand_keywords_brand_type ON brand_keywords(brand_id, keyword_type);
"""


def ensure_data_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "uploads").mkdir(exist_ok=True)
    (DATA_DIR / "exports").mkdir(exist_ok=True)
    (DATA_DIR / "cache").mkdir(exist_ok=True)


def get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    ensure_data_dirs()
    path = db_path or DB_PATH
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def db_session(db_path: Optional[Path] = None) -> Generator[sqlite3.Connection, None, None]:
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Optional[Path] = None) -> None:
    ensure_data_dirs()
    with db_session(db_path) as conn:
        conn.executescript(SCHEMA)


def backup_db(dest_path: Path, db_path: Optional[Path] = None) -> Path:
    ensure_data_dirs()
    src = db_path or DB_PATH
    if not src.exists():
        init_db(db_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest_path)
    return dest_path


def execute_query(query: str, params: tuple = (), fetch: str = "all"):
    with db_session() as conn:
        cur = conn.execute(query, params)
        if fetch == "one":
            return cur.fetchone()
        if fetch == "none":
            return None
        return cur.fetchall()


def execute_many(query: str, params_list: list[tuple]) -> None:
    with db_session() as conn:
        conn.executemany(query, params_list)
