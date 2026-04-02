"""Source ingestion helpers."""

from __future__ import annotations

from uuid import uuid4

from litspark.core.models import Paper
from litspark.core.types import SourceKind
from litspark.services.parse import build_segments_from_text


def ingest_text_source(
    *,
    title: str,
    raw_text: str,
    abstract: str | None = None,
    authors: list[str] | None = None,
    source_url: str | None = None,
    year: int | None = None,
    source_kind: SourceKind = "text",
    metadata: dict[str, object] | None = None,
) -> Paper:
    """Create a paper object from text input.

    The first version keeps ingestion deliberately simple. PDF/DOI/arXiv adapters
    can be added later without changing downstream workflow types.
    """

    normalized_text = raw_text.strip()
    normalized_abstract = (abstract or normalized_text.split("\n", 1)[0]).strip()[:2000]
    paper_id = f"paper-{uuid4().hex[:10]}"
    segments = build_segments_from_text(normalized_text, paper_id=paper_id)
    return Paper(
        paper_id=paper_id,
        title=title.strip(),
        authors=authors or [],
        abstract=normalized_abstract,
        year=year,
        source_url=source_url,
        source_kind=source_kind,
        raw_text=normalized_text,
        segments=segments,
        metadata=metadata or {},
    )
