"""Related-work and citation expansion via OpenAlex."""

from __future__ import annotations

from urllib.parse import quote

import httpx


OPENALEX_WORKS_API = "https://api.openalex.org/works"


def _safe_summary(work: dict) -> str:
    abstract = work.get("abstract")
    if isinstance(abstract, str) and abstract.strip():
        return abstract.strip()
    concepts = [item.get("display_name", "").strip() for item in work.get("concepts", [])[:4] if item.get("display_name")]
    if concepts:
        return f"Related concepts: {', '.join(concepts)}."
    return "No abstract available from OpenAlex."


def _authors_list(work: dict) -> list[str]:
    authorships = work.get("authorships") or []
    names: list[str] = []
    for item in authorships[:6]:
        author = item.get("author") or {}
        name = str(author.get("display_name") or "").strip()
        if name:
            names.append(name)
    return names


def _candidate_from_openalex(work: dict, *, relation: str, seed_title: str) -> dict[str, object]:
    doi = str(work.get("doi") or "").strip()
    openalex_id = str(work.get("id") or "").strip()
    work_id = openalex_id.rsplit("/", 1)[-1] if openalex_id else ""
    title = str(work.get("display_name") or "Untitled").strip()
    year = work.get("publication_year")
    primary = None
    primary_location = work.get("primary_location") or {}
    source = primary_location.get("source") or {}
    if source:
        primary = str(source.get("display_name") or "").strip() or None
    return {
        "source": "openalex",
        "source_label": "OpenAlex",
        "import_kind": "doi" if doi else "",
        "import_value": doi,
        "doi": doi,
        "openalex_id": work_id,
        "title": title,
        "summary": _safe_summary(work),
        "authors": _authors_list(work),
        "published": str(year) if year else "",
        "primary_category": primary or str(work.get("type") or "").strip() or None,
        "source_url": primary_location.get("landing_page_url") or work.get("doi") or openalex_id or "",
        "pdf_url": primary_location.get("pdf_url") or "",
        "metadata": {
            "relation": relation,
            "seed_title": seed_title,
            "cited_by_count": work.get("cited_by_count"),
        },
        "why_found": f"{relation.title()} expansion from {seed_title}",
    }


def _fetch_seed_work(*, doi: str | None = None, title: str | None = None, timeout: float = 20.0) -> dict | None:
    params = {"per-page": 1}
    if doi:
        params["search"] = doi
    elif title:
        params["search"] = title
    else:
        return None
    with httpx.Client(timeout=timeout, headers={"User-Agent": "LitSpark/0.1.0"}) as client:
        response = client.get(OPENALEX_WORKS_API, params=params)
        response.raise_for_status()
        results = response.json().get("results", [])
    return results[0] if results else None


def _fetch_work_by_id(client: httpx.Client, work_id: str) -> dict | None:
    if not work_id:
        return None
    suffix = work_id.rsplit("/", 1)[-1]
    response = client.get(f"{OPENALEX_WORKS_API}/{quote(suffix)}")
    response.raise_for_status()
    return response.json()


def expand_paper_network(*, doi: str | None = None, title: str | None = None, max_results: int = 6, timeout: float = 20.0) -> dict[str, object]:
    seed = _fetch_seed_work(doi=doi, title=title, timeout=timeout)
    if seed is None:
        return {"seed": None, "references": [], "related": []}

    seed_title = str(seed.get("display_name") or title or doi or "seed paper")
    reference_ids = [item for item in (seed.get("referenced_works") or [])[: max_results // 2 or 1] if item]
    related_ids = [item for item in (seed.get("related_works") or [])[: max_results] if item]
    references: list[dict[str, object]] = []
    related: list[dict[str, object]] = []

    with httpx.Client(timeout=timeout, headers={"User-Agent": "LitSpark/0.1.0"}) as client:
        for work_id in reference_ids:
            work = _fetch_work_by_id(client, str(work_id))
            if work:
                references.append(_candidate_from_openalex(work, relation="reference", seed_title=seed_title))
        for work_id in related_ids:
            work = _fetch_work_by_id(client, str(work_id))
            if work:
                related.append(_candidate_from_openalex(work, relation="related", seed_title=seed_title))

    return {
        "seed": {
            "title": seed_title,
            "doi": seed.get("doi"),
            "openalex_id": seed.get("id"),
        },
        "references": references[:max_results],
        "related": related[:max_results],
    }
