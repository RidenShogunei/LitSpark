"""FastAPI app for LitSpark."""

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from litspark.core.schemas import (
    CreateThreadFromArxivRequest,
    CreateThreadFromDoiRequest,
    CreateThreadFromPdfRequest,
    CreateThreadFromTextRequest,
    ReviewIdeaRequest,
    UpdateProviderSettingsRequest,
)
from litspark.core.models import ThreadBundle
from litspark.console.store import persist_bundle
from litspark.db.sqlite_store import list_saved_bundles, load_bundle
from litspark.services.settings_store import load_saved_settings, provider_status, save_settings
from litspark.workflows.thread_builder import (
    create_thread_from_arxiv,
    create_thread_from_doi,
    create_thread_from_pdf,
    create_thread_from_text,
)
from litspark.web.ui import apply_idea_review, render_lab_page, render_settings_page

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
    return RedirectResponse(url="/lab", status_code=302)


@app.get("/lab", response_class=HTMLResponse)
def lab(thread_id: str | None = None, filter: str = Query(default="all")) -> HTMLResponse:
    rows = list_saved_bundles()
    current_bundle = None
    current_thread_id = thread_id
    if current_thread_id is None and rows:
        current_thread_id = str(rows[0]["thread_id"])
    if current_thread_id:
        current_bundle = load_thread_bundle(current_thread_id)
    return HTMLResponse(
        render_lab_page(
            saved_rows=rows,
            current_bundle=current_bundle,
            current_thread_id=current_thread_id,
            active_filter=filter,
        )
    )


@app.get("/lab/settings", response_class=HTMLResponse)
def lab_settings(message: str = "") -> HTMLResponse:
    return HTMLResponse(render_settings_page(settings=load_saved_settings(), status=provider_status(), message=message))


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
    return {"thread_id": bundle.thread.thread_id, "url": f"/lab?thread_id={bundle.thread.thread_id}"}


@app.post("/lab/api/create/doi")
def lab_create_doi(payload: CreateThreadFromDoiRequest) -> dict[str, str]:
    bundle = create_thread_from_doi(topic=payload.topic, doi=payload.doi)
    persist_bundle(bundle)
    return {"thread_id": bundle.thread.thread_id, "url": f"/lab?thread_id={bundle.thread.thread_id}"}


@app.post("/lab/api/create/arxiv")
def lab_create_arxiv(payload: CreateThreadFromArxivRequest) -> dict[str, str]:
    bundle = create_thread_from_arxiv(topic=payload.topic, arxiv_id=payload.arxiv_id)
    persist_bundle(bundle)
    return {"thread_id": bundle.thread.thread_id, "url": f"/lab?thread_id={bundle.thread.thread_id}"}


@app.post("/lab/api/create/pdf")
def lab_create_pdf(payload: CreateThreadFromPdfRequest) -> dict[str, str]:
    bundle = create_thread_from_pdf(topic=payload.topic, pdf_path=payload.pdf_path)
    persist_bundle(bundle)
    return {"thread_id": bundle.thread.thread_id, "url": f"/lab?thread_id={bundle.thread.thread_id}"}


@app.post("/lab/api/ideas/{thread_id}/{idea_id}/review")
def lab_review_idea(thread_id: str, idea_id: str, payload: ReviewIdeaRequest) -> dict[str, object]:
    bundle = load_thread_bundle(thread_id)
    updated = apply_idea_review(bundle, idea_id=idea_id, status=payload.status, note=payload.review_note)
    persist_bundle(updated)
    return bundle_response(updated)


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
