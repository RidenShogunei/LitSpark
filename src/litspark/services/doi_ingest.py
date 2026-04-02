"""DOI ingestion using Crossref and content negotiation where available."""

from __future__ import annotations

import re

import httpx

from litspark.core.models import Paper
from litspark.services.ingest import ingest_text_source


CROSSREF_API = "https://api.crossref.org/works/"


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


def ingest_doi_source(doi: str, timeout: float = 20.0) -> Paper:
    clean_doi = doi.strip()
    with httpx.Client(timeout=timeout, headers={"User-Agent": "LitSpark/0.1.0"}) as client:
        response = client.get(f"{CROSSREF_API}{clean_doi}")
        response.raise_for_status()
        message = response.json()["message"]

    title_list = message.get("title") or [clean_doi]
    abstract = _strip_jats(message.get("abstract") or "")
    authors = _flatten_authors(message.get("author", []))
    year_parts = message.get("issued", {}).get("date-parts", [[None]])
    year = year_parts[0][0]
    landing_url = message.get("URL")
    journal = ((message.get("container-title") or [""]) or [""])[0]
    subtitle = ((message.get("subtitle") or [""]) or [""])[0]
    subjects = message.get("subject") or []
    publisher = message.get("publisher")
    work_type = message.get("type")
    language = message.get("language")
    reference_count = message.get("reference-count")
    citation_count = message.get("is-referenced-by-count")
    published_online = (message.get("published-online", {}).get("date-parts") or [[None, None, None]])[0]
    published_print = (message.get("published-print", {}).get("date-parts") or [[None, None, None]])[0]
    licenses = [item.get("URL") for item in message.get("license", []) if item.get("URL")]
    authors_count = len(authors)

    raw_text_parts = [
        title_list[0],
        abstract or "Abstract unavailable from Crossref.",
        f"DOI: {clean_doi}",
        f"Journal: {journal}" if journal else "",
        f"Subtitle: {subtitle}" if subtitle else "",
        f"Subjects: {', '.join(subjects)}" if subjects else "",
        f"Publisher: {publisher}" if publisher else "",
        f"References: {reference_count}" if reference_count is not None else "",
        f"Citations: {citation_count}" if citation_count is not None else "",
    ]

    return ingest_text_source(
        title=title_list[0],
        raw_text="\n\n".join(part for part in raw_text_parts if part),
        abstract=abstract or None,
        authors=authors,
        source_url=landing_url,
        year=year,
        source_kind="doi",
        metadata={
            "doi": clean_doi,
            "journal": journal,
            "subtitle": subtitle,
            "subjects": subjects,
            "publisher": publisher,
            "work_type": work_type,
            "language": language,
            "reference_count": reference_count,
            "citation_count": citation_count,
            "published_online": [part for part in published_online if part is not None],
            "published_print": [part for part in published_print if part is not None],
            "license_urls": licenses,
            "authors_count": authors_count,
        },
    )
