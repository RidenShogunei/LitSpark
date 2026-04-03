"""SQLite persistence for LitSpark bundles."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from litspark.core.models import BackgroundJobStatus, CollectionSession


DEFAULT_DB_PATH = Path(".litspark") / "litspark.db"


def resolve_db_path(db_path: str | None = None) -> Path:
    path = Path(db_path) if db_path else DEFAULT_DB_PATH
    path = path.expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def connect(db_path: str | None = None) -> sqlite3.Connection:
    path = resolve_db_path(db_path)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str | None = None) -> Path:
    path = resolve_db_path(db_path)
    with connect(str(path)) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS bundles (
                thread_id TEXT PRIMARY KEY,
                topic TEXT NOT NULL,
                paper_id TEXT NOT NULL,
                paper_title TEXT NOT NULL,
                source_kind TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                bundle_json TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS evidence_cards (
                card_id TEXT PRIMARY KEY,
                thread_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                summary TEXT NOT NULL,
                section_name TEXT,
                page_number INTEGER,
                quote_text TEXT,
                FOREIGN KEY(thread_id) REFERENCES bundles(thread_id)
            );

            CREATE TABLE IF NOT EXISTS ideas (
                idea_id TEXT PRIMARY KEY,
                thread_id TEXT NOT NULL,
                title TEXT NOT NULL,
                hypothesis TEXT NOT NULL,
                novelty_reason TEXT NOT NULL,
                experiment_sketch TEXT NOT NULL,
                support_json TEXT NOT NULL,
                FOREIGN KEY(thread_id) REFERENCES bundles(thread_id)
            );

            CREATE TABLE IF NOT EXISTS collection_sessions (
                session_id TEXT PRIMARY KEY,
                topic TEXT NOT NULL,
                source TEXT NOT NULL,
                rounds INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                session_json TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS background_jobs (
                job_id TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                status TEXT NOT NULL,
                progress REAL NOT NULL DEFAULT 0.0,
                message TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                result_json TEXT NOT NULL DEFAULT '{}',
                error_text TEXT NOT NULL DEFAULT ''
            );
            """
        )
    return path


def save_bundle(bundle, db_path: str | None = None) -> Path:
    path = init_db(db_path)
    with connect(str(path)) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO bundles (
                thread_id, topic, paper_id, paper_title, source_kind, bundle_json
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                bundle.thread.thread_id,
                bundle.thread.topic,
                (bundle.paper.paper_id if bundle.paper else (bundle.papers[0].paper_id if bundle.papers else "")),
                (bundle.paper.title if bundle.paper else (bundle.papers[0].title if bundle.papers else "")),
                (bundle.paper.source_kind if bundle.paper else (bundle.papers[0].source_kind if bundle.papers else "text")),
                json.dumps(bundle.model_dump(), ensure_ascii=False),
            ),
        )
        conn.execute("DELETE FROM evidence_cards WHERE thread_id = ?", (bundle.thread.thread_id,))
        conn.execute("DELETE FROM ideas WHERE thread_id = ?", (bundle.thread.thread_id,))
        for card in bundle.evidence_cards:
            citation = card.citations[0] if card.citations else None
            conn.execute(
                """
                INSERT OR REPLACE INTO evidence_cards (
                    card_id, thread_id, kind, summary, section_name, page_number, quote_text
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    card.card_id,
                    bundle.thread.thread_id,
                    card.kind,
                    card.summary,
                    citation.section if citation else None,
                    citation.page if citation else None,
                    citation.quote if citation else None,
                ),
            )
        for idea in bundle.ideas:
            conn.execute(
                """
                INSERT OR REPLACE INTO ideas (
                    idea_id, thread_id, title, hypothesis, novelty_reason, experiment_sketch, support_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    idea.idea_id,
                    bundle.thread.thread_id,
                    idea.title,
                    idea.hypothesis,
                    idea.novelty_reason,
                    idea.experiment_sketch,
                    json.dumps(idea.supporting_evidence_ids, ensure_ascii=False),
                ),
            )
        conn.commit()
    return path


def list_saved_bundles(db_path: str | None = None) -> list[sqlite3.Row]:
    path = init_db(db_path)
    with connect(str(path)) as conn:
        rows = conn.execute(
            """
            SELECT thread_id, topic, paper_title, source_kind, created_at
            FROM bundles
            ORDER BY created_at DESC
            """
        ).fetchall()
    return list(rows)


def load_bundle(thread_id: str, db_path: str | None = None) -> dict | None:
    path = init_db(db_path)
    with connect(str(path)) as conn:
        row = conn.execute(
            "SELECT bundle_json FROM bundles WHERE thread_id = ?",
            (thread_id,),
        ).fetchone()
    if row is None:
        return None
    return json.loads(row["bundle_json"])


def save_collection_session(session: CollectionSession, db_path: str | None = None) -> Path:
    path = init_db(db_path)
    with connect(str(path)) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO collection_sessions (
                session_id, topic, source, rounds, session_json
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (
                session.session_id,
                session.topic,
                session.source,
                session.rounds,
                json.dumps(session.model_dump(), ensure_ascii=False),
            ),
        )
        conn.commit()
    return path


def load_collection_session(session_id: str, db_path: str | None = None) -> dict | None:
    path = init_db(db_path)
    with connect(str(path)) as conn:
        row = conn.execute(
            "SELECT session_json FROM collection_sessions WHERE session_id = ?",
            (session_id,),
        ).fetchone()
    if row is None:
        return None
    return json.loads(row["session_json"])


def list_collection_sessions(db_path: str | None = None) -> list[sqlite3.Row]:
    path = init_db(db_path)
    with connect(str(path)) as conn:
        rows = conn.execute(
            """
            SELECT session_id, topic, source, rounds, created_at
            FROM collection_sessions
            ORDER BY created_at DESC
            """
        ).fetchall()
    return list(rows)


def save_job_status(job: BackgroundJobStatus, db_path: str | None = None) -> Path:
    path = init_db(db_path)
    with connect(str(path)) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO background_jobs (
                job_id, kind, status, progress, message, created_at, updated_at, result_json, error_text
            ) VALUES (?, ?, ?, ?, ?, COALESCE((SELECT created_at FROM background_jobs WHERE job_id = ?), CURRENT_TIMESTAMP), CURRENT_TIMESTAMP, ?, ?)
            """,
            (
                job.job_id,
                job.kind,
                job.status,
                job.progress,
                job.message,
                job.job_id,
                json.dumps(job.result, ensure_ascii=False),
                job.error,
            ),
        )
        conn.commit()
    return path


def load_job_status(job_id: str, db_path: str | None = None) -> dict | None:
    path = init_db(db_path)
    with connect(str(path)) as conn:
        row = conn.execute(
            """
            SELECT job_id, kind, status, progress, message, created_at, updated_at, result_json, error_text
            FROM background_jobs
            WHERE job_id = ?
            """,
            (job_id,),
        ).fetchone()
    if row is None:
        return None
    return {
        "job_id": row["job_id"],
        "kind": row["kind"],
        "status": row["status"],
        "progress": row["progress"],
        "message": row["message"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "result": json.loads(row["result_json"] or "{}"),
        "error": row["error_text"] or "",
    }


def list_job_statuses(db_path: str | None = None) -> list[sqlite3.Row]:
    path = init_db(db_path)
    with connect(str(path)) as conn:
        rows = conn.execute(
            """
            SELECT job_id, kind, status, progress, message, created_at, updated_at, error_text
            FROM background_jobs
            ORDER BY updated_at DESC
            """
        ).fetchall()
    return list(rows)
