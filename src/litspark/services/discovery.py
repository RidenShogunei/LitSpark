"""Internet-connected paper discovery across multiple providers."""

from __future__ import annotations

from litspark.services.arxiv_search import ArxivRateLimitError, search_arxiv_papers
from litspark.services.crossref_search import search_crossref_works


def _normalize_arxiv_results(items: list[dict[str, object]]) -> list[dict[str, object]]:
    normalized: list[dict[str, object]] = []
    for item in items:
        normalized.append(
            {
                "source": "arxiv",
                "source_label": "arXiv",
                "import_kind": "arxiv",
                "import_value": item.get("arxiv_id", ""),
                "arxiv_id": item.get("arxiv_id", ""),
                "title": item.get("title", ""),
                "summary": item.get("summary", ""),
                "authors": item.get("authors", []),
                "published": item.get("published", ""),
                "primary_category": item.get("primary_category"),
                "source_url": item.get("source_url"),
                "metadata": {},
            }
        )
    return normalized


def _dedupe_results(items: list[dict[str, object]]) -> list[dict[str, object]]:
    seen: set[str] = set()
    deduped: list[dict[str, object]] = []
    for item in items:
        key = (
            str(item.get("source", "")).lower(),
            str(item.get("import_value", "")).lower(),
            str(item.get("title", "")).strip().lower(),
        )
        joined = "|".join(key)
        if joined in seen:
            continue
        seen.add(joined)
        deduped.append(item)
    return deduped


def search_paper_candidates(query: str, max_results: int = 8, source: str = "all") -> list[dict[str, object]]:
    clean_source = source.strip().lower() or "all"
    capped = max(1, min(max_results, 12))
    arxiv_results: list[dict[str, object]] = []
    crossref_results: list[dict[str, object]] = []

    if clean_source in {"all", "arxiv"}:
        arxiv_cap = capped if clean_source == "arxiv" else max(1, capped // 2)
        try:
            arxiv_results = _normalize_arxiv_results(search_arxiv_papers(query, max_results=arxiv_cap))
        except ArxivRateLimitError:
            if clean_source == "arxiv":
                return []
            arxiv_results = []

    if clean_source in {"all", "crossref"}:
        crossref_cap = capped if clean_source == "crossref" else max(1, capped - len(arxiv_results))
        crossref_results = search_crossref_works(query, max_results=crossref_cap)

    merged = _dedupe_results(arxiv_results + crossref_results)
    return merged[:capped]
