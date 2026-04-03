"""Crossref discovery helpers for internet paper search."""

from __future__ import annotations

import re

import httpx


CROSSREF_WORKS_API = "https://api.crossref.org/works"


def _flatten_authors(items: list[dict]) -> list[str]:
    names: list[str] = []
    for item in items:
        given = item.get("given", "").strip()
        family = item.get("family", "").strip()
        full = " ".join(part for part in (given, family) if part)
        if full:
            names.append(full)
    return names


def _strip_jats(text: str) -> str:
    return re.sub(r"<[^>]+>", " ", text).replace("\n", " ").strip()


def search_crossref_works(query: str, max_results: int = 6, timeout: float = 20.0) -> list[dict[str, object]]:
    clean_query = query.strip()
    if not clean_query:
        return []

    params = {
        "query": clean_query,
        "rows": max(1, min(max_results, 12)),
        "select": ",".join(
            [
                "DOI",
                "title",
                "author",
                "published-print",
                "published-online",
                "issued",
                "container-title",
                "publisher",
                "type",
                "subject",
                "abstract",
                "URL",
                "score",
            ]
        ),
    }

    with httpx.Client(timeout=timeout, headers={"User-Agent": "LitSpark/0.1.0"}) as client:
        response = client.get(CROSSREF_WORKS_API, params=params)
        response.raise_for_status()
        items = response.json().get("message", {}).get("items", [])

    results: list[dict[str, object]] = []
    for item in items:
        titles = item.get("title") or []
        title = str(titles[0]).strip() if titles else "Untitled"
        abstract = _strip_jats(item.get("abstract") or "")
        authors = _flatten_authors(item.get("author", []))
        issued_parts = item.get("issued", {}).get("date-parts", [[None]])
        issued_year = issued_parts[0][0]
        journal_titles = item.get("container-title") or []
        published = None
        published_online = (item.get("published-online", {}).get("date-parts") or [[None, None, None]])[0]
        published_print = (item.get("published-print", {}).get("date-parts") or [[None, None, None]])[0]
        for parts in (published_online, published_print):
            values = [str(part) for part in parts if part is not None]
            if values:
                published = "-".join(values)
                break
        if not published and issued_year:
            published = str(issued_year)

        doi = (item.get("DOI") or "").strip()
        results.append(
            {
                "source": "crossref",
                "source_label": "Crossref",
                "import_kind": "doi",
                "import_value": doi,
                "doi": doi,
                "title": title,
                "summary": abstract or "Abstract unavailable from Crossref.",
                "authors": authors,
                "published": published,
                "primary_category": ((journal_titles[0] if journal_titles else "") or item.get("type") or "").strip() or None,
                "source_url": item.get("URL"),
                "metadata": {
                    "publisher": item.get("publisher"),
                    "work_type": item.get("type"),
                    "subjects": item.get("subject") or [],
                    "score": item.get("score"),
                },
            }
        )
    return results
