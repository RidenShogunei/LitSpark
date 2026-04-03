"""FastAPI app for LitSpark."""

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from litspark.core.schemas import (
    ArxivSearchRequest,
    BulkImportRequest,
    CreateThreadFromArxivRequest,
    CreateThreadFromDoiRequest,
    CreateThreadFromPdfRequest,
    CreateThreadFromTextRequest,
    DiscoverySearchRequest,
    ExpandPaperNetworkRequest,
    ReviewIdeaRequest,
    TopicCollectionRequest,
    UpdateProviderSettingsRequest,
)
from litspark.core.models import ThreadBundle
from litspark.console.store import persist_bundle
from litspark.db.sqlite_store import (
    list_collection_sessions,
    list_job_statuses,
    list_saved_bundles,
    load_bundle,
    load_collection_session,
    load_job_status,
)
from litspark.services.collection import collect_topic_candidates
from litspark.services.discovery import search_paper_candidates
from litspark.services.job_runner import get_memory_job, start_bulk_import_job, start_collection_job
from litspark.services.openalex_expand import expand_paper_network
from litspark.services.settings_store import load_saved_settings, provider_status, save_settings
from litspark.services.arxiv_search import search_arxiv_papers
from litspark.workflows.thread_builder import (
    create_thread_from_arxiv,
    create_thread_from_doi,
    create_thread_from_pdf,
    create_thread_from_text,
)
from litspark.web.ui import (
    apply_idea_review,
    render_dashboard_page,
    render_history_page,
    render_papers_page,
    render_review_page,
    render_settings_page,
    render_workspace_fragment,
)

app = FastAPI(title="LitSpark", version="0.1.0")
app.mount(
    "/lab/static",
    StaticFiles(directory=str(Path(__file__).resolve().parent.parent / "web" / "static")),
    name="lab-static",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/provider/status")
def provider_health() -> dict[str, str | bool]:
    return provider_status()


def load_thread_bundle(thread_id: str) -> ThreadBundle:
    loaded = load_bundle(thread_id)
    if loaded is None:
        raise HTTPException(status_code=404, detail=f"Saved thread not found: {thread_id}")
    return ThreadBundle.model_validate(loaded)


def bundle_response(bundle) -> dict:
    payload = bundle.model_dump()
    ideas_by_id = {idea.idea_id: idea.model_dump() for idea in bundle.ideas}
    ranked_ideas: list[dict] = []
    winner_idea = None
    if bundle.tournament:
        for ranking in bundle.tournament.rankings:
            row = {
                "rank": ranking.rank,
                "score": ranking.score,
                "rationale": ranking.rationale,
                "review_status": ideas_by_id.get(ranking.idea_id, {}).get("review_status"),
                "review_note": ideas_by_id.get(ranking.idea_id, {}).get("review_note"),
                "idea": ideas_by_id.get(ranking.idea_id),
            }
            ranked_ideas.append(row)
            if ranking.idea_id == bundle.tournament.winner_idea_id:
                winner_idea = row
    payload["winner_idea"] = winner_idea
    payload["ranked_ideas"] = ranked_ideas
    return payload


@app.get("/", response_class=RedirectResponse)
def root() -> RedirectResponse:
    return RedirectResponse(url="/lab/dashboard", status_code=302)


@app.get("/lab", response_class=RedirectResponse)
def lab_root() -> RedirectResponse:
    return RedirectResponse(url="/lab/dashboard", status_code=302)


@app.get("/lab/dashboard", response_class=HTMLResponse)
def lab_dashboard() -> HTMLResponse:
    rows = list_saved_bundles()
    recent_bundle = None
    if rows:
        recent_bundle = load_thread_bundle(str(rows[0]["thread_id"]))
    return HTMLResponse(
        render_dashboard_page(
            saved_rows=rows,
            provider=provider_status(),
            recent_bundle=recent_bundle,
        )
    )


@app.get("/lab/papers", response_class=HTMLResponse)
def lab_papers(
    query: str = "",
    topic: str = "",
    source: str = Query(default="all"),
    rounds: int = Query(default=3, ge=1, le=6),
    include_expansion: bool = Query(default=True),
    min_score: float = Query(default=0.2, ge=0.0, le=1.0),
    max_results: int = Query(default=8, ge=1, le=12),
    session_id: str = "",
) -> HTMLResponse:
    rows = list_saved_bundles()
    recent_sessions = list_collection_sessions()[:6]
    session_payload = load_collection_session(session_id) if session_id else None
    collection = (
        collect_topic_candidates(
            query,
            rounds=rounds,
            source=source,
            per_round=max_results,
            min_score=min_score,
            include_expansion=include_expansion,
        )
        if query.strip()
        else None
    )
    search_results = (collection or session_payload or {}).get("candidates", [])
    query_plan = (collection or session_payload or {}).get("query_plan", [])
    session_meta = session_payload or {}
    return HTMLResponse(
        render_papers_page(
            saved_rows=rows,
            search_query=query,
            search_results=search_results,
            topic_hint=topic,
            source_filter=source,
            rounds=rounds,
            include_expansion=include_expansion,
            min_score=min_score,
            query_plan=query_plan,
            recent_sessions=recent_sessions,
            active_session_id=session_meta.get("session_id", ""),
        )
    )


@app.get("/lab/review", response_class=HTMLResponse)
def lab_review(thread_id: str | None = None, filter: str = Query(default="all")) -> HTMLResponse:
    rows = list_saved_bundles()
    current_bundle = None
    current_thread_id = thread_id
    if current_thread_id is None and rows:
        current_thread_id = str(rows[0]["thread_id"])
    if current_thread_id:
        current_bundle = load_thread_bundle(current_thread_id)
    return HTMLResponse(render_review_page(saved_rows=rows, current_bundle=current_bundle, current_thread_id=current_thread_id, active_filter=filter))


@app.get("/lab/settings", response_class=HTMLResponse)
def lab_settings(message: str = "") -> HTMLResponse:
    return HTMLResponse(render_settings_page(settings=load_saved_settings(), status=provider_status(), message=message))


@app.get("/lab/history", response_class=HTMLResponse)
def lab_history() -> HTMLResponse:
    return HTMLResponse(
        render_history_page(
            sessions=list_collection_sessions()[:20],
            jobs=list_job_statuses()[:20],
            saved_rows=list_saved_bundles()[:20],
        )
    )


@app.post("/lab/api/settings")
def lab_settings_save_json(payload: UpdateProviderSettingsRequest) -> dict[str, object]:
    path = save_settings(payload.model_dump())
    return {
        "saved": True,
        "path": str(path),
        "status": provider_status(),
        "settings": load_saved_settings(),
    }


@app.post("/lab/api/create/text")
def lab_create_text(payload: CreateThreadFromTextRequest) -> dict[str, str]:
    bundle = create_thread_from_text(
        topic=payload.topic,
        title=payload.title,
        text=payload.text,
        authors=payload.authors,
        source_url=payload.source_url,
        year=payload.year,
    )
    persist_bundle(bundle)
    return {"thread_id": bundle.thread.thread_id, "url": f"/lab/review?thread_id={bundle.thread.thread_id}"}


@app.post("/lab/api/create/doi")
def lab_create_doi(payload: CreateThreadFromDoiRequest) -> dict[str, str]:
    bundle = create_thread_from_doi(topic=payload.topic, doi=payload.doi)
    persist_bundle(bundle)
    return {"thread_id": bundle.thread.thread_id, "url": f"/lab/review?thread_id={bundle.thread.thread_id}"}


@app.post("/lab/api/create/arxiv")
def lab_create_arxiv(payload: CreateThreadFromArxivRequest) -> dict[str, str]:
    bundle = create_thread_from_arxiv(topic=payload.topic, arxiv_id=payload.arxiv_id)
    persist_bundle(bundle)
    return {"thread_id": bundle.thread.thread_id, "url": f"/lab/review?thread_id={bundle.thread.thread_id}"}


@app.post("/lab/api/create/pdf")
def lab_create_pdf(payload: CreateThreadFromPdfRequest) -> dict[str, str]:
    bundle = create_thread_from_pdf(topic=payload.topic, pdf_path=payload.pdf_path)
    persist_bundle(bundle)
    return {"thread_id": bundle.thread.thread_id, "url": f"/lab/review?thread_id={bundle.thread.thread_id}"}


@app.post("/lab/api/ideas/{thread_id}/{idea_id}/review")
def lab_review_idea(thread_id: str, idea_id: str, payload: ReviewIdeaRequest) -> dict[str, object]:
    bundle = load_thread_bundle(thread_id)
    updated = apply_idea_review(bundle, idea_id=idea_id, status=payload.status, note=payload.review_note)
    persist_bundle(updated)
    return bundle_response(updated)


@app.get("/lab/api/workspace/{thread_id}", response_class=HTMLResponse)
def lab_workspace_fragment(thread_id: str, filter: str = Query(default="all")) -> HTMLResponse:
    bundle = load_thread_bundle(thread_id)
    return HTMLResponse(render_workspace_fragment(bundle, filter))


@app.post("/lab/api/search/arxiv")
def lab_search_arxiv(payload: ArxivSearchRequest) -> dict[str, object]:
    return {"query": payload.query, "results": search_arxiv_papers(payload.query, payload.max_results)}


@app.post("/lab/api/search/discovery")
def lab_search_discovery(payload: DiscoverySearchRequest) -> dict[str, object]:
    return {
        "query": payload.query,
        "source": payload.source,
        "results": search_paper_candidates(payload.query, payload.max_results, payload.source),
    }


@app.post("/lab/api/collect/topic")
def lab_collect_topic(payload: TopicCollectionRequest) -> dict[str, object]:
    job = start_collection_job(
        topic=payload.topic,
        rounds=payload.rounds,
        source=payload.source,
        per_round=payload.per_round,
        min_score=payload.min_score,
        include_expansion=payload.include_expansion,
    )
    return job.model_dump()


@app.post("/lab/api/expand/paper")
def lab_expand_paper(payload: ExpandPaperNetworkRequest) -> dict[str, object]:
    return expand_paper_network(
        doi=payload.doi or None,
        title=payload.title or None,
        max_results=payload.max_results,
    )


@app.post("/lab/api/import/bulk")
def lab_bulk_import(payload: BulkImportRequest) -> dict[str, object]:
    job = start_bulk_import_job(
        topic=payload.topic,
        items=[item.model_dump() for item in payload.items],
        prefer_pdf_download=payload.prefer_pdf_download,
        combine_into_one=payload.combine_into_one,
    )
    return job.model_dump()


@app.get("/lab/api/jobs/{job_id}")
def lab_job_status(job_id: str) -> dict[str, object]:
    memory_job = get_memory_job(job_id)
    if memory_job is not None:
        return memory_job.model_dump()
    stored = load_job_status(job_id)
    if stored is None:
        raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
    return stored


@app.post("/lab/api/jobs/{job_id}/retry")
def lab_retry_job(job_id: str) -> dict[str, object]:
    job = load_job_status(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
    if job["kind"] == "collection":
        result = job.get("result") or {}
        message = job.get("message", "")
        session_id = result.get("session_id")
        session = load_collection_session(session_id) if session_id else None
        if session is None:
            raise HTTPException(status_code=400, detail="Cannot retry collection without a saved session.")
        retried = start_collection_job(
            topic=session["topic"],
            rounds=int(session.get("rounds") or 3),
            source=str(session.get("source") or "all"),
            per_round=8,
            min_score=0.2,
            include_expansion=True,
        )
        return retried.model_dump()
    raise HTTPException(status_code=400, detail=f"Retry not supported for job kind: {job['kind']}")


@app.post("/threads/from-text")
def threads_from_text(payload: CreateThreadFromTextRequest) -> dict:
    bundle = create_thread_from_text(
        topic=payload.topic,
        title=payload.title,
        text=payload.text,
        authors=payload.authors,
        source_url=payload.source_url,
        year=payload.year,
    )
    return bundle_response(bundle)


@app.post("/threads/from-doi")
def threads_from_doi(payload: CreateThreadFromDoiRequest) -> dict:
    bundle = create_thread_from_doi(topic=payload.topic, doi=payload.doi)
    return bundle_response(bundle)


@app.post("/threads/from-arxiv")
def threads_from_arxiv(payload: CreateThreadFromArxivRequest) -> dict:
    bundle = create_thread_from_arxiv(topic=payload.topic, arxiv_id=payload.arxiv_id)
    return bundle_response(bundle)


@app.post("/threads/from-pdf")
def threads_from_pdf(payload: CreateThreadFromPdfRequest) -> dict:
    bundle = create_thread_from_pdf(topic=payload.topic, pdf_path=payload.pdf_path)
    return bundle_response(bundle)
