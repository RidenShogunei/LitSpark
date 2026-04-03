"""Lightweight background jobs for collection and bulk import."""

from __future__ import annotations

from datetime import datetime, timezone
from threading import Lock, Thread
from uuid import uuid4

from litspark.core.models import BackgroundJobStatus, CollectionSession
from litspark.db.sqlite_store import save_collection_session, save_job_status
from litspark.services.arxiv_ingest import ingest_arxiv_source
from litspark.services.collection import collect_topic_candidates
from litspark.services.doi_ingest import ingest_doi_source
from litspark.services.pdf_download import download_pdf_to_cache
from litspark.services.pdf_ingest import ingest_pdf_source
from litspark.workflows.thread_builder import (
    create_thread_from_arxiv,
    create_thread_from_doi,
    create_thread_from_pdf,
    create_thread_from_papers,
)
from litspark.console.store import persist_bundle


_JOBS: dict[str, BackgroundJobStatus] = {}
_LOCK = Lock()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _store(job: BackgroundJobStatus) -> BackgroundJobStatus:
    with _LOCK:
        _JOBS[job.job_id] = job
    save_job_status(job)
    return job


def get_memory_job(job_id: str) -> BackgroundJobStatus | None:
    with _LOCK:
        return _JOBS.get(job_id)


def start_collection_job(*, topic: str, rounds: int, source: str, per_round: int, min_score: float, include_expansion: bool) -> BackgroundJobStatus:
    job = BackgroundJobStatus(
        job_id=f"job-{uuid4().hex[:10]}",
        kind="collection",
        status="queued",
        message="Queued collection pipeline",
        progress=0.0,
        created_at=_now_iso(),
        updated_at=_now_iso(),
    )
    _store(job)

    def _run() -> None:
        current = job.model_copy(update={"status": "running", "message": "Collecting topic candidates", "progress": 0.15, "updated_at": _now_iso()})
        _store(current)
        try:
            payload = collect_topic_candidates(
                topic,
                rounds=rounds,
                source=source,
                per_round=per_round,
                min_score=min_score,
                include_expansion=include_expansion,
            )
            session = CollectionSession(
                session_id=f"session-{uuid4().hex[:10]}",
                topic=topic,
                source=source,
                rounds=rounds,
                query_plan=payload.get("query_plan", []),
                candidates=payload.get("candidates", []),
                created_at=_now_iso(),
            )
            save_collection_session(session)
            completed = current.model_copy(
                update={
                    "status": "completed",
                    "message": f"Collected {len(session.candidates)} candidates",
                    "progress": 1.0,
                    "result": {"session_id": session.session_id, "candidate_count": len(session.candidates)},
                    "updated_at": _now_iso(),
                }
            )
            _store(completed)
        except Exception as exc:  # pragma: no cover
            failed = current.model_copy(
                update={
                    "status": "failed",
                    "message": "Collection failed",
                    "error": str(exc),
                    "updated_at": _now_iso(),
                }
            )
            _store(failed)

    Thread(target=_run, daemon=True).start()
    return job


def _import_paper(item: dict, prefer_pdf_download: bool):
    if prefer_pdf_download and item.get("pdf_url"):
        cached_pdf = download_pdf_to_cache(item["pdf_url"], title_hint=item.get("title") or item.get("import_value") or "paper")
        return ingest_pdf_source(str(cached_pdf))
    if item.get("import_kind") == "arxiv" and item.get("import_value"):
        return ingest_arxiv_source(item["import_value"])
    if item.get("import_kind") == "doi" and item.get("import_value"):
        return ingest_doi_source(item["import_value"])
    raise ValueError(f"Unsupported import target: {item.get('title') or item.get('import_value')}")


def start_bulk_import_job(*, topic: str, items: list[dict], prefer_pdf_download: bool, combine_into_one: bool = False) -> BackgroundJobStatus:
    job = BackgroundJobStatus(
        job_id=f"job-{uuid4().hex[:10]}",
        kind="bulk-import",
        status="queued",
        message="Queued bulk import",
        progress=0.0,
        created_at=_now_iso(),
        updated_at=_now_iso(),
    )
    _store(job)

    def _run() -> None:
        total = max(1, len(items[:10]))
        created: list[dict[str, str]] = []
        errors: list[str] = []
        imported_papers = []
        current = job.model_copy(update={"status": "running", "message": "Importing selected papers", "progress": 0.05, "updated_at": _now_iso()})
        _store(current)
        for index, item in enumerate(items[:10], start=1):
            try:
                if combine_into_one:
                    imported_papers.append(_import_paper(item, prefer_pdf_download))
                else:
                    bundle = None
                    if prefer_pdf_download and item.get("pdf_url"):
                        cached_pdf = download_pdf_to_cache(item["pdf_url"], title_hint=item.get("title") or item.get("import_value") or "paper")
                        bundle = create_thread_from_pdf(topic=topic, pdf_path=str(cached_pdf))
                    elif item.get("import_kind") == "arxiv" and item.get("import_value"):
                        bundle = create_thread_from_arxiv(topic=topic, arxiv_id=item["import_value"])
                    elif item.get("import_kind") == "doi" and item.get("import_value"):
                        bundle = create_thread_from_doi(topic=topic, doi=item["import_value"])

                    if bundle is None:
                        errors.append(f"Unsupported import target: {item.get('title') or item.get('import_value')}")
                    else:
                        persist_bundle(bundle)
                        created.append({"thread_id": bundle.thread.thread_id, "url": f"/lab/review?thread_id={bundle.thread.thread_id}", "title": bundle.paper.title})
            except Exception as exc:  # pragma: no cover
                errors.append(f"{item.get('title') or item.get('import_value')}: {exc}")

            progress = round(index / total, 3)
            current = current.model_copy(
                update={
                    "progress": progress,
                    "message": f"Imported {index}/{total}",
                    "updated_at": _now_iso(),
                    "result": {"created": created, "errors": errors},
                }
            )
            _store(current)

        if combine_into_one and imported_papers:
            try:
                bundle = create_thread_from_papers(topic=topic, papers=imported_papers)
                persist_bundle(bundle)
                created.append({"thread_id": bundle.thread.thread_id, "url": f"/lab/review?thread_id={bundle.thread.thread_id}", "title": bundle.paper.title})
            except Exception as exc:  # pragma: no cover
                errors.append(f"Combined review thread: {exc}")

        final_status = "completed" if not errors else "completed"
        completed = current.model_copy(
            update={
                "status": final_status,
                "progress": 1.0,
                "message": f"Imported {len(created)} thread(s)" if not combine_into_one else f"Built {len(created)} combined review thread(s)",
                "result": {"created": created, "errors": errors, "first_url": created[0]["url"] if created else ""},
                "updated_at": _now_iso(),
            }
        )
        _store(completed)

    Thread(target=_run, daemon=True).start()
    return job
