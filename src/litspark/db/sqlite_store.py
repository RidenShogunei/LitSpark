"""SQLite persistence for LitSpark bundles."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path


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
                bundle.paper.paper_id,
                bundle.paper.title,
                bundle.paper.source_kind,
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
