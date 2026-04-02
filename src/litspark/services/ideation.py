"""Idea generation based on evidence cards."""

from __future__ import annotations

from collections import defaultdict
from uuid import uuid4

from litspark.core.models import EvidenceCard, Idea
from litspark.prompts.ideation import IDEATION_PROMPT
from litspark.services.provider_factory import get_default_provider


def _group_evidence(cards: list[EvidenceCard]) -> dict[str, list[EvidenceCard]]:
    grouped: dict[str, list[EvidenceCard]] = defaultdict(list)
    for card in cards:
        grouped[card.kind].append(card)
    return grouped


def generate_grounded_ideas(topic: str, evidence_cards: list[EvidenceCard]) -> list[Idea]:
    provider = get_default_provider()
    if provider is not None:
        try:
            llm_ideas = generate_grounded_ideas_with_llm(topic, evidence_cards, provider)
            if llm_ideas:
                return llm_ideas
        except Exception:
            pass

    grouped = _group_evidence(evidence_cards)
    methods = grouped.get("method", [])
    limitations = grouped.get("limitation", [])
    results = grouped.get("result", [])
    claims = grouped.get("claim", [])

    primary = methods[:1] + limitations[:1] + results[:1]
    if not primary:
        primary = claims[:2]

    supporting_ids = [card.card_id for card in primary]
    summary_fragment = primary[0].summary if primary else f"recent evidence around {topic}"

    idea_one = Idea(
        idea_id=f"idea-{uuid4().hex[:10]}",
        title=f"{topic}: Robustness Audit",
        hypothesis=f"A structured audit around '{summary_fragment}' will reveal failure modes that are currently hidden by aggregate reporting.",
        novelty_reason="It turns paper reading into a falsifiable map of assumptions, not just a summary.",
        risks=[
            "The source evidence may be too narrow for a strong claim.",
            "Heuristic evidence extraction may merge distinct ideas.",
        ],
        supporting_evidence_ids=supporting_ids,
        experiment_sketch="Collect 10-20 related papers, normalize evidence cards, then compare assumptions, metrics, and failure cases across them.",
    )

    idea_two = Idea(
        idea_id=f"idea-{uuid4().hex[:10]}",
        title=f"{topic}: Limitation-Driven Method Proposal",
        hypothesis="The most credible new method ideas come from clustering recurring limitations rather than brainstorming from scratch.",
        novelty_reason="It constrains ideation to what the literature itself says is broken.",
        risks=[
            "Recurring limitations may reflect dataset artifacts instead of core problems.",
            "Evidence coverage may be insufficient early on.",
        ],
        supporting_evidence_ids=[
            card.card_id for card in (limitations[:2] or claims[:2] or evidence_cards[:2])
        ],
        experiment_sketch="Extract recurring limitations, group them into themes, and propose one intervention per theme with explicit evaluation criteria.",
    )

    return [idea_one, idea_two]


def generate_grounded_ideas_with_llm(topic: str, evidence_cards: list[EvidenceCard], provider) -> list[Idea]:
    evidence_summary = "\n".join(
        f"- [{card.card_id}] ({card.kind}) {card.summary}" for card in evidence_cards[:8]
    )
    prompt = (
        f"{IDEATION_PROMPT}\n\n"
        f"Topic: {topic}\n"
        f"Evidence:\n{evidence_summary}\n\n"
        "Write 2 concise grounded ideas. For each idea use this format:\n"
        "TITLE: ...\nHYPOTHESIS: ...\nNOVELTY: ...\nRISKS: ...\nEXPERIMENT: ...\nSUPPORT: card_id, card_id\n"
    )
    text = provider.generate_text(prompt, system_prompt=IDEATION_PROMPT)
    chunks = [chunk.strip() for chunk in text.split("TITLE:") if chunk.strip()]
    ideas: list[Idea] = []
    fallback_support = [card.card_id for card in evidence_cards[:2]]
    for chunk in chunks[:2]:
        lines = [line.strip() for line in chunk.splitlines() if line.strip()]
        title = lines[0]
        fields: dict[str, str] = {}
        for line in lines[1:]:
            if ":" in line:
                key, value = line.split(":", 1)
                fields[key.strip().upper()] = value.strip()
        support = [item.strip() for item in fields.get("SUPPORT", "").split(",") if item.strip()]
        if not support:
            support = list(fallback_support)
        ideas.append(
            Idea(
                idea_id=f"idea-{uuid4().hex[:10]}",
                title=title[:160],
                hypothesis=fields.get("HYPOTHESIS", "Hypothesis unavailable."),
                novelty_reason=fields.get("NOVELTY", "Novelty reason unavailable."),
                risks=[item.strip() for item in fields.get("RISKS", "").split(";") if item.strip()],
                supporting_evidence_ids=support,
                experiment_sketch=fields.get("EXPERIMENT", "Experiment sketch unavailable."),
            )
        )
    return ideas
