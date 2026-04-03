"""High-level orchestration for the first LitSpark workflow."""

from __future__ import annotations

from uuid import uuid4

from litspark.core.models import Paper, ResearchThread, ThreadBundle
from litspark.services.critique import critique_ideas
from litspark.services.evidence import build_evidence_cards
from litspark.services.ideation import generate_grounded_ideas
from litspark.services.ingest import ingest_text_source
from litspark.services.synthesis import build_cross_paper_synthesis
from litspark.services.tournament import run_idea_tournament


def create_thread_from_text(
    *,
    topic: str,
    title: str,
    text: str,
    authors: list[str] | None = None,
    source_url: str | None = None,
    year: int | None = None,
) -> ThreadBundle:
    paper = ingest_text_source(
        title=title,
        raw_text=text,
        authors=authors,
        source_url=source_url,
        year=year,
    )
    evidence_cards = build_evidence_cards(paper)
    ideas = critique_ideas(topic, evidence_cards, generate_grounded_ideas(topic, evidence_cards))

    thread = ResearchThread(
        thread_id=f"thread-{uuid4().hex[:10]}",
        topic=topic,
        papers=[paper.paper_id],
        evidence_ids=[card.card_id for card in evidence_cards],
        idea_ids=[idea.idea_id for idea in ideas],
    )
    tournament = run_idea_tournament(topic, ideas)
    return ThreadBundle(
        paper=paper,
        papers=[paper],
        evidence_cards=evidence_cards,
        ideas=ideas,
        thread=thread,
        tournament=tournament,
        synthesis=None,
    )


def _combine_papers(papers: list[Paper]) -> Paper:
    primary = papers[0]
    combined_text = "\n\n".join(paper.raw_text for paper in papers if paper.raw_text.strip())
    combined_segments = []
    order = 0
    for paper in papers:
        for segment in paper.segments:
            combined_segments.append(segment.model_copy(update={"order": order}))
            order += 1
    title = primary.title if len(papers) == 1 else f"{primary.title} + {len(papers) - 1} more"
    abstract_parts = [paper.abstract.strip() for paper in papers[:3] if paper.abstract.strip()]
    return Paper(
        paper_id=f"paper-{uuid4().hex[:10]}",
        title=title,
        authors=primary.authors,
        abstract="\n\n".join(abstract_parts)[:2000],
        year=primary.year,
        source_url=primary.source_url,
        source_kind=primary.source_kind,
        raw_text=combined_text,
        segments=combined_segments,
        metadata={
            "paper_count": len(papers),
            "paper_titles": [paper.title for paper in papers],
            "source_kinds": [paper.source_kind for paper in papers],
        },
    )


def _build_bundle(topic: str, paper: Paper, papers: list[Paper] | None = None) -> ThreadBundle:
    source_papers = papers or [paper]
    evidence_cards = build_evidence_cards(paper)
    ideas = critique_ideas(topic, evidence_cards, generate_grounded_ideas(topic, evidence_cards))
    thread = ResearchThread(
        thread_id=f"thread-{uuid4().hex[:10]}",
        topic=topic,
        papers=[item.paper_id for item in source_papers],
        evidence_ids=[card.card_id for card in evidence_cards],
        idea_ids=[idea.idea_id for idea in ideas],
    )
    tournament = run_idea_tournament(topic, ideas)
    synthesis = build_cross_paper_synthesis(source_papers, evidence_cards)
    return ThreadBundle(
        paper=paper,
        papers=source_papers,
        evidence_cards=evidence_cards,
        ideas=ideas,
        thread=thread,
        tournament=tournament,
        synthesis=synthesis,
    )


def create_thread_from_pdf(*, topic: str, pdf_path: str) -> ThreadBundle:
    from litspark.services.pdf_ingest import ingest_pdf_source

    paper = ingest_pdf_source(pdf_path)
    return _build_bundle(topic, paper)


def create_thread_from_doi(*, topic: str, doi: str) -> ThreadBundle:
    from litspark.services.doi_ingest import ingest_doi_source

    paper = ingest_doi_source(doi)
    return _build_bundle(topic, paper)


def create_thread_from_arxiv(*, topic: str, arxiv_id: str) -> ThreadBundle:
    from litspark.services.arxiv_ingest import ingest_arxiv_source

    paper = ingest_arxiv_source(arxiv_id)
    return _build_bundle(topic, paper)


def create_thread_from_papers(*, topic: str, papers: list[Paper]) -> ThreadBundle:
    if not papers:
        raise ValueError("At least one paper is required to build a thread.")
    combined = _combine_papers(papers)
    return _build_bundle(topic, combined, papers=papers)
