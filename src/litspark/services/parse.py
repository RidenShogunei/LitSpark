"""Parsing and segmentation helpers."""

from __future__ import annotations

import re
from uuid import uuid4

from litspark.core.models import SourceSegment


def split_into_paragraphs(raw_text: str) -> list[str]:
    paragraphs = [chunk.strip() for chunk in raw_text.split("\n\n")]
    return [chunk for chunk in paragraphs if chunk]


def first_sentences(text: str, limit: int = 2) -> str:
    sentences = [part.strip() for part in text.replace("\n", " ").split(".") if part.strip()]
    if not sentences:
        return text[:280]
    return ". ".join(sentences[:limit]).strip() + "."


SECTION_PATTERN = re.compile(r"^((\d+(\.\d+)*)\s+)?[A-Z][A-Za-z0-9 ,:/()\-]{3,}$")


def looks_like_section_heading(text: str) -> bool:
    stripped = text.strip()
    if len(stripped) > 120:
        return False
    if "\n" in stripped:
        return False
    return bool(SECTION_PATTERN.match(stripped))


def build_segments_from_text(raw_text: str, *, paper_id: str) -> list[SourceSegment]:
    segments: list[SourceSegment] = []
    current_section = "unknown"
    paragraphs = split_into_paragraphs(raw_text)
    for index, paragraph in enumerate(paragraphs):
        if looks_like_section_heading(paragraph):
            current_section = paragraph.strip()
            continue
        segments.append(
            SourceSegment(
                segment_id=f"seg-{uuid4().hex[:10]}",
                paper_id=paper_id,
                text=paragraph,
                section=current_section,
                order=index,
            )
        )
    if not segments:
        for index, paragraph in enumerate(paragraphs):
            segments.append(
                SourceSegment(
                    segment_id=f"seg-{uuid4().hex[:10]}",
                    paper_id=paper_id,
                    text=paragraph,
                    section="unknown",
                    order=index,
                )
            )
    return segments
