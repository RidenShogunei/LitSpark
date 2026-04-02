"""Evidence extraction.

The first implementation is heuristic on purpose. Later versions can swap this
out for an LLM-backed extractor that still emits the same typed objects.
"""

from __future__ import annotations

from uuid import uuid4

from litspark.core.models import CitationSpan, EvidenceCard, Paper
from litspark.prompts.evidence import EVIDENCE_EXTRACTION_PROMPT
from litspark.services.parse import first_sentences, split_into_paragraphs
from litspark.services.provider_factory import get_default_provider


KEYWORD_MAP = {
    "method": ("we propose", "method", "approach", "architecture", "framework"),
    "result": ("result", "improve", "outperform", "accuracy", "performance"),
    "limitation": ("limitation", "however", "fails", "weakness", "challenge"),
    "question": ("future work", "open question", "unclear", "why", "whether"),
}


def infer_kind(paragraph: str) -> str:
    lowered = paragraph.lower()
    for kind, keywords in KEYWORD_MAP.items():
        if any(keyword in lowered for keyword in keywords):
            return kind
    return "claim"


def build_evidence_cards(paper: Paper, max_cards: int = 8) -> list[EvidenceCard]:
    provider = get_default_provider()
    if provider is not None:
        try:
            llm_cards = build_evidence_cards_with_llm(paper, provider, max_cards=max_cards)
            if llm_cards:
                return llm_cards
        except Exception:
            pass

    cards: list[EvidenceCard] = []
    segments = paper.segments or []
    if not segments:
        segments = []
        for index, paragraph in enumerate(split_into_paragraphs(paper.raw_text)):
            segments.append(
                type("TmpSegment", (), {"text": paragraph, "page": None, "section": "unknown", "order": index})()
            )
    for segment in segments[:max_cards]:
        paragraph = segment.text
        summary = first_sentences(paragraph, limit=2)
        quote = paragraph[:400]
        cards.append(
            EvidenceCard(
                card_id=f"ev-{uuid4().hex[:10]}",
                paper_id=paper.paper_id,
                kind=infer_kind(paragraph),
                summary=summary,
                citations=[
                    CitationSpan(
                        paper_id=paper.paper_id,
                        section=segment.section,
                        quote=quote,
                        page=segment.page,
                    )
                ],
                confidence=0.55,
            )
        )
    return cards


def build_evidence_cards_with_llm(
    paper: Paper,
    provider,
    max_cards: int = 8,
) -> list[EvidenceCard]:
    segments = paper.segments[:max_cards] if paper.segments else []
    if not segments:
        return []
    cards: list[EvidenceCard] = []
    for segment in segments:
        paragraph = segment.text
        prompt = (
            f"{EVIDENCE_EXTRACTION_PROMPT}\n\n"
            f"Paper title: {paper.title}\n\n"
            f"Paragraph:\n{paragraph}\n\n"
            "Return one short evidence summary."
        )
        summary = provider.generate_text(prompt, system_prompt=EVIDENCE_EXTRACTION_PROMPT).strip()
        if not summary:
            continue
        cards.append(
            EvidenceCard(
                card_id=f"ev-{uuid4().hex[:10]}",
                paper_id=paper.paper_id,
                kind=infer_kind(paragraph),
                summary=summary[:400],
                citations=[
                    CitationSpan(
                        paper_id=paper.paper_id,
                        section=segment.section,
                        quote=paragraph[:400],
                        page=segment.page,
                    )
                ],
                confidence=0.75,
            )
        )
    return cards
