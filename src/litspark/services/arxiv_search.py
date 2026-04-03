"""arXiv discovery helpers for agent-collected paper intake."""

from __future__ import annotations

import time
import xml.etree.ElementTree as ET

import httpx


ARXIV_API = "https://export.arxiv.org/api/query"


class ArxivRateLimitError(RuntimeError):
    """Raised when arXiv returns HTTP 429 after retry."""


def search_arxiv_papers(
    query: str,
    max_results: int = 6,
    timeout: float = 20.0,
    retries: int = 1,
    retry_delay_seconds: float = 1.2,
) -> list[dict[str, object]]:
    clean_query = query.strip()
    if not clean_query:
        return []
    params = {
        "search_query": f"all:{clean_query}",
        "start": 0,
        "max_results": max(1, min(max_results, 12)),
        "sortBy": "relevance",
        "sortOrder": "descending",
    }
    response = None
    last_error: Exception | None = None
    with httpx.Client(timeout=timeout, headers={"User-Agent": "LitSpark/0.1.0"}) as client:
        for attempt in range(retries + 1):
            try:
                response = client.get(ARXIV_API, params=params)
                response.raise_for_status()
                break
            except httpx.HTTPStatusError as exc:
                last_error = exc
                if exc.response.status_code == 429:
                    if attempt < retries:
                        time.sleep(retry_delay_seconds * (attempt + 1))
                        continue
                    raise ArxivRateLimitError(f"arXiv rate limited query: {clean_query}") from exc
                raise
    if response is None:
        if last_error:
            raise last_error
        return []
    root = ET.fromstring(response.text)
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    results: list[dict[str, object]] = []
    for entry in root.findall("atom:entry", ns):
        entry_id = (entry.findtext("atom:id", default="", namespaces=ns) or "").strip()
        raw_arxiv_id = entry_id.rsplit("/", 1)[-1]
        arxiv_id = raw_arxiv_id.split("v", 1)[0] if raw_arxiv_id else ""
        title = (entry.findtext("atom:title", default="", namespaces=ns) or "").strip()
        summary = (entry.findtext("atom:summary", default="", namespaces=ns) or "").strip()
        authors = [
            (node.findtext("atom:name", default="", namespaces=ns) or "").strip()
            for node in entry.findall("atom:author", ns)
        ]
        published = (entry.findtext("atom:published", default="", namespaces=ns) or "").strip()
        primary_category = None
        primary_node = entry.find("{http://arxiv.org/schemas/atom}primary_category")
        if primary_node is not None:
            primary_category = primary_node.attrib.get("term")
        pdf_url = ""
        for link in entry.findall("atom:link", ns):
            if link.attrib.get("title") == "pdf":
                pdf_url = link.attrib.get("href", "").strip()
                break
        results.append(
            {
                "arxiv_id": arxiv_id,
                "title": title,
                "summary": summary,
                "authors": [name for name in authors if name],
                "published": published,
                "primary_category": primary_category,
                "source_url": entry_id,
                "pdf_url": pdf_url,
            }
        )
    return results
