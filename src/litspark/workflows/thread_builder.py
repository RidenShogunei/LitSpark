"""High-level orchestration for the first LitSpark workflow."""

from __future__ import annotations

from uuid import uuid4

from litspark.core.models import ResearchThread, ThreadBundle
from litspark.services.critique import critique_ideas
from litspark.services.evidence import build_evidence_cards
from litspark.services.ideation import generate_grounded_ideas
from litspark.services.ingest import ingest_text_source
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
        evidence_cards=evidence_cards,
        ideas=ideas,
        thread=thread,
        tournament=tournament,
    )


def _build_bundle(topic: str, paper) -> ThreadBundle:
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
    return ThreadBundle(paper=paper, evidence_cards=evidence_cards, ideas=ideas, thread=thread, tournament=tournament)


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
