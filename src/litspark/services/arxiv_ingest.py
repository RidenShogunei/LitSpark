"""arXiv ingestion using the public Atom feed."""

from __future__ import annotations

import xml.etree.ElementTree as ET

import httpx

from litspark.core.models import Paper
from litspark.services.ingest import ingest_text_source


ARXIV_API = "https://export.arxiv.org/api/query"


def ingest_arxiv_source(arxiv_id: str, timeout: float = 20.0) -> Paper:
    params = {"id_list": arxiv_id.strip()}
    with httpx.Client(timeout=timeout, headers={"User-Agent": "LitSpark/0.1.0"}) as client:
        response = client.get(ARXIV_API, params=params)
        response.raise_for_status()
    root = ET.fromstring(response.text)
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    entry = root.find("atom:entry", ns)
    if entry is None:
        raise ValueError(f"Could not find arXiv entry for {arxiv_id}")

    title = (entry.findtext("atom:title", default="", namespaces=ns) or arxiv_id).strip()
    summary = (entry.findtext("atom:summary", default="", namespaces=ns) or "").strip()
    authors = [
        (node.findtext("atom:name", default="", namespaces=ns) or "").strip()
        for node in entry.findall("atom:author", ns)
    ]
    published = entry.findtext("atom:published", default="", namespaces=ns)
    updated = entry.findtext("atom:updated", default="", namespaces=ns)
    year = int(published[:4]) if published[:4].isdigit() else None
    source_url = entry.findtext("atom:id", default="", namespaces=ns).strip() or None
    comment = entry.findtext("{http://arxiv.org/schemas/atom}comment", default="").strip()
    journal_ref = entry.findtext("{http://arxiv.org/schemas/atom}journal_ref", default="").strip()
    doi = entry.findtext("{http://arxiv.org/schemas/atom}doi", default="").strip()
    primary_category = None
    primary_node = entry.find("{http://arxiv.org/schemas/atom}primary_category")
    if primary_node is not None:
        primary_category = primary_node.attrib.get("term")
    categories = [node.attrib.get("term", "").strip() for node in entry.findall("atom:category", ns)]
    pdf_url = None
    for link in entry.findall("atom:link", ns):
        title = link.attrib.get("title", "")
        if title == "pdf":
            pdf_url = link.attrib.get("href")
            break

    raw_text = "\n\n".join(
        [
            title,
            summary or "Summary unavailable from arXiv.",
            f"arXiv ID: {arxiv_id.strip()}",
            f"Primary category: {primary_category}" if primary_category else "",
            f"Categories: {', '.join(categories)}" if categories else "",
            f"Comment: {comment}" if comment else "",
            f"Journal ref: {journal_ref}" if journal_ref else "",
            f"DOI: {doi}" if doi else "",
        ]
    )
    return ingest_text_source(
        title=title,
        raw_text=raw_text,
        abstract=summary or None,
        authors=[name for name in authors if name],
        source_url=source_url,
        year=year,
        source_kind="arxiv",
        metadata={
            "arxiv_id": arxiv_id.strip(),
            "published": published,
            "updated": updated,
            "primary_category": primary_category,
            "categories": [category for category in categories if category],
            "pdf_url": pdf_url,
            "comment": comment,
            "journal_ref": journal_ref,
            "doi": doi or None,
            "authors_count": len([name for name in authors if name]),
        },
    )
