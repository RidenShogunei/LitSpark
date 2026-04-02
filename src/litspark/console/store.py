"""Persistence helpers for console workflows."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from litspark.db.sqlite_store import save_bundle as save_bundle_to_db


def ensure_runs_dir(root: str | Path = ".litspark") -> Path:
    path = Path(root).expanduser().resolve() / "runs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_bundle_json(bundle, *, output_path: str | None = None) -> Path:
    if output_path:
        path = Path(output_path).expanduser().resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
    else:
        runs_dir = ensure_runs_dir()
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        slug = bundle.thread.thread_id
        path = runs_dir / f"{timestamp}-{slug}.json"
    path.write_text(json.dumps(bundle.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def persist_bundle(bundle, *, json_output_path: str | None = None, db_path: str | None = None) -> tuple[Path, Path]:
    json_path = save_bundle_json(bundle, output_path=json_output_path)
    sqlite_path = save_bundle_to_db(bundle, db_path=db_path)
    return json_path, sqlite_path
