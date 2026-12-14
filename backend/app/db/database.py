"""SQLite async database connection wrapper (using stdlib sqlite3 + asyncio.to_thread) and schema initialization."""

import asyncio
import sqlite3
from pathlib import Path
from typing import Any

from app.core.config import get_settings

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    checksum TEXT NOT NULL,
    file_path TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    page_count INTEGER NOT NULL,
    chunk_count INTEGER NOT NULL,
    status TEXT NOT NULL,
    warnings_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS document_chunks (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    page_number INTEGER NOT NULL,
    chunk_index INTEGER NOT NULL,
    text TEXT NOT NULL,
    char_start INTEGER NOT NULL DEFAULT 0,
    char_end INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_chunks_doc_page ON document_chunks(document_id, page_number);

CREATE TABLE IF NOT EXISTS analyses (
    id TEXT PRIMARY KEY,
    prompt TEXT NOT NULL,
    mode TEXT NOT NULL,
    document_id TEXT,
    draft_text TEXT NOT NULL,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    verifier_provider TEXT NOT NULL,
    verifier_model TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    fallback_used INTEGER NOT NULL DEFAULT 0,
    evidence_origin TEXT NOT NULL,
    overall_trust_score REAL NOT NULL,
    verified_count INTEGER NOT NULL,
    uncertain_count INTEGER NOT NULL,
    hallucinated_count INTEGER NOT NULL,
    verification_error_count INTEGER NOT NULL,
    total_duration_ms INTEGER NOT NULL,
    warnings_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS claims (
    id TEXT NOT NULL,
    analysis_id TEXT NOT NULL,
    claim_order INTEGER NOT NULL,
    original_text TEXT NOT NULL,
    resolved_claim TEXT NOT NULL,
    current_text TEXT NOT NULL,
    is_factual INTEGER NOT NULL DEFAULT 1,
    is_healed INTEGER NOT NULL DEFAULT 0,
    healed_reverified INTEGER NOT NULL DEFAULT 0,
    healed_at TEXT,
    status TEXT NOT NULL,
    confidence INTEGER NOT NULL,
    evidence_relationship TEXT NOT NULL,
    verdict_rationale TEXT NOT NULL,
    defender_summary TEXT NOT NULL,
    skeptic_summary TEXT NOT NULL,
    corrected_text TEXT,
    missing_context_notes TEXT,
    verification_error_json TEXT,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (analysis_id, id),
    FOREIGN KEY (analysis_id) REFERENCES analyses(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS evidence_items (
    id TEXT NOT NULL,
    analysis_id TEXT NOT NULL,
    claim_id TEXT NOT NULL,
    source_type TEXT NOT NULL,
    source_origin TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT,
    snippet TEXT NOT NULL,
    publisher TEXT,
    published_at TEXT,
    retrieved_at TEXT NOT NULL,
    source_quality TEXT NOT NULL,
    source_signals_json TEXT NOT NULL DEFAULT '[]',
    signal_details_json TEXT NOT NULL DEFAULT '{}',
    page_number INTEGER,
    document_id TEXT,
    chunk_id TEXT,
    PRIMARY KEY (analysis_id, claim_id, id),
    FOREIGN KEY (analysis_id) REFERENCES analyses(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS claim_relationships (
    id TEXT NOT NULL,
    analysis_id TEXT NOT NULL,
    source_claim_id TEXT NOT NULL,
    target_claim_id TEXT NOT NULL,
    rel_type TEXT NOT NULL,
    explanation TEXT NOT NULL,
    confidence INTEGER NOT NULL DEFAULT 75,
    PRIMARY KEY (analysis_id, id),
    FOREIGN KEY (analysis_id) REFERENCES analyses(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS agent_events (
    id TEXT NOT NULL,
    analysis_id TEXT NOT NULL,
    claim_id TEXT,
    stage TEXT NOT NULL,
    role TEXT NOT NULL,
    status TEXT NOT NULL,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    summary TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (analysis_id, id),
    FOREIGN KEY (analysis_id) REFERENCES analyses(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS evaluation_runs (
    id TEXT PRIMARY KEY,
    dataset_version TEXT NOT NULL,
    provider TEXT NOT NULL,
    model_id TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    use_multi_agent INTEGER NOT NULL DEFAULT 1,
    config_json TEXT NOT NULL DEFAULT '{}',
    metrics_json TEXT NOT NULL,
    results_json TEXT NOT NULL,
    total_duration_ms INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
"""


class AsyncCursor:
    """Async wrapper around sqlite3.Cursor."""

    def __init__(self, cursor: sqlite3.Cursor) -> None:
        self._cursor = cursor

    @property
    def rowcount(self) -> int:
        return self._cursor.rowcount

    async def fetchone(self) -> sqlite3.Row | None:
        return await asyncio.to_thread(self._cursor.fetchone)

    async def fetchall(self) -> list[sqlite3.Row]:
        return await asyncio.to_thread(self._cursor.fetchall)


class AsyncSQLiteConnection:
    """Non-blocking async facade over sqlite3.Connection safe for Python 3.13/Windows."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    async def execute(self, sql: str, params: tuple[Any, ...] | list[Any] = ()) -> AsyncCursor:
        cur = await asyncio.to_thread(self._conn.execute, sql, params)
        return AsyncCursor(cur)

    async def executemany(self, sql: str, seq_of_params: list[tuple[Any, ...]]) -> AsyncCursor:
        cur = await asyncio.to_thread(self._conn.executemany, sql, seq_of_params)
        return AsyncCursor(cur)

    async def executescript(self, sql: str) -> None:
        await asyncio.to_thread(self._conn.executescript, sql)

    async def commit(self) -> None:
        await asyncio.to_thread(self._conn.commit)

    async def rollback(self) -> None:
        await asyncio.to_thread(self._conn.rollback)

    async def close(self) -> None:
        await asyncio.to_thread(self._conn.close)


async def get_db_connection(db_path: str | None = None) -> AsyncSQLiteConnection:
    """Open an async SQLite connection with foreign keys enabled."""
    resolved = db_path or get_settings().SQLITE_PATH
    Path(resolved).parent.mkdir(parents=True, exist_ok=True)

    def _open() -> sqlite3.Connection:
        conn = sqlite3.connect(resolved, check_same_thread=False, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    raw = await asyncio.to_thread(_open)
    return AsyncSQLiteConnection(raw)


async def init_db(db_path: str | None = None) -> None:
    """Create database tables if they do not exist and apply additive SaaS migrations."""
    from app.db.migrations import run_migrations

    conn = await get_db_connection(db_path)
    try:
        await conn.executescript(SCHEMA_SQL)
        await conn.commit()
        await run_migrations(conn)
    finally:
        await conn.close()
