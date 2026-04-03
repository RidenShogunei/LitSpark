"""Core typed objects for the evidence-first research workflow."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from litspark.core.types import SourceKind

EvidenceKind = Literal["claim", "method", "result", "limitation", "question"]
IdeaReviewStatus = Literal["pending", "shortlisted", "rejected"]


class SourceSegment(BaseModel):
    segment_id: str
    paper_id: str
    text: str
    page: int | None = None
    section: str = "unknown"
    order: int


class Paper(BaseModel):
    paper_id: str
    title: str
    authors: list[str] = Field(default_factory=list)
    abstract: str = ""
    year: int | None = None
    source_url: str | None = None
    source_kind: SourceKind = "text"
    raw_text: str
    segments: list[SourceSegment] = Field(default_factory=list)
    metadata: dict[str, object] = Field(default_factory=dict)


class CitationSpan(BaseModel):
    paper_id: str
    section: str = "unknown"
    quote: str
    page: int | None = None


class EvidenceCard(BaseModel):
    card_id: str
    paper_id: str
    kind: EvidenceKind
    summary: str
    citations: list[CitationSpan]
    confidence: float = Field(ge=0.0, le=1.0)


class Idea(BaseModel):
    idea_id: str
    title: str
    hypothesis: str
    novelty_reason: str
    risks: list[str] = Field(default_factory=list)
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    experiment_sketch: str
    critique: "IdeaCritique | None" = None
    review_status: IdeaReviewStatus = "pending"
    review_note: str = ""


class IdeaCritique(BaseModel):
    score: float = Field(ge=0.0, le=10.0)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    revision_note: str = ""


class IdeaRanking(BaseModel):
    idea_id: str
    rank: int = Field(ge=1)
    score: float = Field(ge=0.0, le=10.0)
    rationale: str = ""


class IdeaTournament(BaseModel):
    winner_idea_id: str
    rankings: list[IdeaRanking] = Field(default_factory=list)
    summary: str = ""


class ResearchThread(BaseModel):
    thread_id: str
    topic: str
    papers: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    idea_ids: list[str] = Field(default_factory=list)


class ThreadBundle(BaseModel):
    paper: Paper
    papers: list[Paper] = Field(default_factory=list)
    evidence_cards: list[EvidenceCard]
    ideas: list[Idea]
    thread: ResearchThread
    tournament: IdeaTournament | None = None
    synthesis: "CrossPaperSynthesis | None" = None


class CollectionSession(BaseModel):
    session_id: str
    topic: str
    source: str = "all"
    rounds: int = 1
    query_plan: list[dict[str, Any]] = Field(default_factory=list)
    candidates: list[dict[str, Any]] = Field(default_factory=list)
    created_at: str | None = None


class BackgroundJobStatus(BaseModel):
    job_id: str
    kind: str
    status: Literal["queued", "running", "completed", "failed"] = "queued"
    message: str = ""
    progress: float = Field(default=0.0, ge=0.0, le=1.0)
    result: dict[str, Any] = Field(default_factory=dict)
    error: str = ""
    created_at: str | None = None
    updated_at: str | None = None


class SynthesisPoint(BaseModel):
    label: str
    summary: str
    evidence_ids: list[str] = Field(default_factory=list)
    paper_titles: list[str] = Field(default_factory=list)


class MethodComparisonRow(BaseModel):
    paper_title: str
    method_signal: str
    result_signal: str
    limitation_signal: str


class CrossPaperSynthesis(BaseModel):
    consensus: list[SynthesisPoint] = Field(default_factory=list)
    conflicts: list[SynthesisPoint] = Field(default_factory=list)
    open_questions: list[SynthesisPoint] = Field(default_factory=list)
    method_table: list[MethodComparisonRow] = Field(default_factory=list)
