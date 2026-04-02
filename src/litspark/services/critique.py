"""Idea critique and revision loop."""

from __future__ import annotations

from litspark.core.models import EvidenceCard, Idea, IdeaCritique
from litspark.prompts.critique import IDEA_CRITIQUE_PROMPT, IDEA_REVISION_PROMPT
from litspark.services.provider_factory import get_default_provider


def critique_ideas(topic: str, evidence_cards: list[EvidenceCard], ideas: list[Idea]) -> list[Idea]:
    provider = get_default_provider()
    if provider is not None:
        try:
            return critique_ideas_with_llm(topic, evidence_cards, ideas, provider)
        except Exception:
            pass
    return critique_ideas_heuristic(evidence_cards, ideas)


def critique_ideas_heuristic(evidence_cards: list[EvidenceCard], ideas: list[Idea]) -> list[Idea]:
    supported = {card.card_id for card in evidence_cards}
    critiqued: list[Idea] = []
    for idea in ideas:
        matched_support = [item for item in idea.supporting_evidence_ids if item in supported]
        score = 6.5 + min(len(matched_support), 3) * 0.7
        weaknesses = []
        if len(matched_support) < 2:
            weaknesses.append("Support is thin; the idea relies on too few evidence cards.")
        if "audit" in idea.title.lower():
            weaknesses.append("The idea may stay descriptive unless tied to a concrete intervention.")
        else:
            weaknesses.append("The intervention needs a sharper benchmark and stronger failure criteria.")

        strengths = [
            "The idea is grounded in cited evidence rather than free-form brainstorming.",
            "The idea can be converted into an experiment plan.",
        ]
        revised = idea.model_copy(deep=True)
        revised.critique = IdeaCritique(
            score=min(score, 9.5),
            strengths=strengths,
            weaknesses=weaknesses,
            revision_note="Tighten the benchmark and require at least two independent supporting evidence cards for the core claim.",
        )
        critiqued.append(apply_heuristic_revision(revised))
    return critiqued


def critique_ideas_with_llm(
    topic: str,
    evidence_cards: list[EvidenceCard],
    ideas: list[Idea],
    provider,
) -> list[Idea]:
    evidence_summary = "\n".join(
        f"- [{card.card_id}] ({card.kind}) {card.summary}" for card in evidence_cards[:8]
    )
    critiqued: list[Idea] = []
    for idea in ideas:
        prompt = (
            f"{IDEA_CRITIQUE_PROMPT}\n\n"
            f"Topic: {topic}\n"
            f"Idea title: {idea.title}\n"
            f"Hypothesis: {idea.hypothesis}\n"
            f"Novelty: {idea.novelty_reason}\n"
            f"Experiment: {idea.experiment_sketch}\n"
            f"Support IDs: {', '.join(idea.supporting_evidence_ids)}\n\n"
            f"Evidence:\n{evidence_summary}\n\n"
            "Return exactly:\n"
            "SCORE: <0-10>\n"
            "STRENGTHS: item ; item\n"
            "WEAKNESSES: item ; item\n"
            "REVISION: <one sentence>\n"
        )
        text = provider.generate_text(prompt, system_prompt=IDEA_CRITIQUE_PROMPT)
        fields: dict[str, str] = {}
        for line in text.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                fields[key.strip().upper()] = value.strip()
        try:
            score = float(fields.get("SCORE", "7.0"))
        except ValueError:
            score = 7.0
        revised = idea.model_copy(deep=True)
        revised.critique = IdeaCritique(
            score=max(0.0, min(score, 10.0)),
            strengths=[item.strip() for item in fields.get("STRENGTHS", "").split(";") if item.strip()],
            weaknesses=[item.strip() for item in fields.get("WEAKNESSES", "").split(";") if item.strip()],
            revision_note=fields.get("REVISION", "Make the benchmark and success criteria more explicit."),
        )
        critiqued.append(revise_idea_with_llm(topic, evidence_summary, revised, provider))
    return critiqued


def apply_heuristic_revision(idea: Idea) -> Idea:
    revised = idea.model_copy(deep=True)
    critique = revised.critique
    if critique is None:
        return revised

    if critique.revision_note:
        revised.title = f"{revised.title} (Revised)"
        revised.hypothesis = f"{revised.hypothesis} This revised version narrows the claim to a directly testable benchmark."
        revised.novelty_reason = f"{revised.novelty_reason} The revision reduces scope and makes the comparison more falsifiable."
        revised.experiment_sketch = (
            f"Pilot study first. {revised.experiment_sketch} Revision focus: {critique.revision_note}"
        )
    if critique.score < 7.5 and "Underpowered evaluation plan." not in revised.risks:
        revised.risks.append("Underpowered evaluation plan.")
    return revised


def revise_idea_with_llm(topic: str, evidence_summary: str, idea: Idea, provider) -> Idea:
    critique = idea.critique
    if critique is None:
        return idea

    prompt = (
        f"{IDEA_REVISION_PROMPT}\n\n"
        f"Topic: {topic}\n"
        f"Original title: {idea.title}\n"
        f"Original hypothesis: {idea.hypothesis}\n"
        f"Original novelty: {idea.novelty_reason}\n"
        f"Original experiment: {idea.experiment_sketch}\n"
        f"Original risks: {'; '.join(idea.risks)}\n"
        f"Support IDs: {', '.join(idea.supporting_evidence_ids)}\n"
        f"Critique score: {critique.score:.1f}\n"
        f"Weaknesses: {'; '.join(critique.weaknesses)}\n"
        f"Revision instruction: {critique.revision_note}\n\n"
        f"Evidence:\n{evidence_summary}\n"
    )
    text = provider.generate_text(prompt, system_prompt=IDEA_REVISION_PROMPT)
    fields: dict[str, str] = {}
    for line in text.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip().upper()] = value.strip()

    revised = idea.model_copy(deep=True)
    revised.title = fields.get("TITLE", revised.title)
    revised.hypothesis = fields.get("HYPOTHESIS", revised.hypothesis)
    revised.novelty_reason = fields.get("NOVELTY", revised.novelty_reason)
    revised.experiment_sketch = fields.get("EXPERIMENT", revised.experiment_sketch)
    risks = [item.strip() for item in fields.get("RISKS", "").split(";") if item.strip()]
    if risks:
        revised.risks = risks
    return revised
