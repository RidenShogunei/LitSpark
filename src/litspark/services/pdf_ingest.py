"""PDF ingestion helpers."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from litspark.core.models import Paper, SourceSegment
from litspark.services.parse import looks_like_section_heading


def extract_pdf_text(pdf_path: str) -> str:
    from pypdf import PdfReader

    reader = PdfReader(pdf_path)
    parts: list[str] = []
    for page in reader.pages:
        parts.append(page.extract_text() or "")
    return "\n\n".join(part.strip() for part in parts if part.strip())


def extract_pdf_segments(pdf_path: str, *, paper_id: str) -> tuple[str, list[SourceSegment]]:
    from pypdf import PdfReader

    reader = PdfReader(pdf_path)
    segments: list[SourceSegment] = []
    raw_parts: list[str] = []
    current_section = "unknown"
    order = 0

    for page_index, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if not text:
            continue
        raw_parts.append(text)
        chunks = [chunk.strip() for chunk in text.split("\n\n") if chunk.strip()]
        for chunk in chunks:
            if looks_like_section_heading(chunk):
                current_section = chunk
                continue
            segments.append(
                SourceSegment(
                    segment_id=f"seg-{uuid4().hex[:10]}",
                    paper_id=paper_id,
                    text=chunk,
                    page=page_index,
                    section=current_section,
                    order=order,
                )
            )
            order += 1

    return "\n\n".join(raw_parts), segments


def ingest_pdf_source(pdf_path: str) -> Paper:
    path = Path(pdf_path).expanduser().resolve()
    paper_id = f"paper-{uuid4().hex[:10]}"
    text, segments = extract_pdf_segments(str(path), paper_id=paper_id)
    if not text.strip():
        raise ValueError(f"No extractable text found in PDF: {path}")
    abstract = text.split("\n", 1)[0][:500]
    return Paper(
        paper_id=paper_id,
        title=path.stem,
        abstract=abstract,
        source_url=str(path),
        source_kind="pdf",
        raw_text=text,
        segments=segments,
    )
