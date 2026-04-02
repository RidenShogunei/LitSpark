"""Rank revised ideas and select a current winner."""

from __future__ import annotations

from itertools import combinations

from litspark.core.models import Idea, IdeaRanking, IdeaTournament
from litspark.prompts.tournament import IDEA_PAIRWISE_PROMPT, IDEA_TOURNAMENT_PROMPT
from litspark.services.provider_factory import get_default_provider


def run_idea_tournament(topic: str, ideas: list[Idea]) -> IdeaTournament | None:
    if not ideas:
        return None
    provider = get_default_provider()
    if provider is not None:
        try:
            tournament = run_idea_tournament_with_llm(topic, ideas, provider)
            if tournament is not None and tournament.rankings:
                return tournament
        except Exception:
            pass
    return run_idea_tournament_heuristic(ideas)


def _idea_base_score(idea: Idea) -> float:
    critique_score = idea.critique.score if idea.critique else 6.0
    support_bonus = min(len(idea.supporting_evidence_ids), 3) * 0.35
    risk_penalty = min(len(idea.risks), 3) * 0.15
    return max(0.0, min(10.0, critique_score + support_bonus - risk_penalty))


def _pairwise_preference(left: Idea, right: Idea) -> tuple[str, str]:
    left_score = _idea_base_score(left)
    right_score = _idea_base_score(right)
    if left_score >= right_score:
        return left.idea_id, "Wins on stronger combined critique score, evidence support, and manageable risk."
    return right.idea_id, "Wins on stronger combined critique score, evidence support, and manageable risk."


def _single_idea_tournament(idea: Idea) -> IdeaTournament:
    return IdeaTournament(
        winner_idea_id=idea.idea_id,
        rankings=[
            IdeaRanking(
                idea_id=idea.idea_id,
                rank=1,
                score=round(_idea_base_score(idea), 2),
                rationale="Only candidate in the current tournament.",
            )
        ],
        summary="Only one idea was available, so it is the current winner by default.",
    )


def run_idea_tournament_heuristic(ideas: list[Idea]) -> IdeaTournament:
    if len(ideas) == 1:
        return _single_idea_tournament(ideas[0])

    wins = {idea.idea_id: 0 for idea in ideas}
    for left, right in combinations(ideas, 2):
        winner_id, _ = _pairwise_preference(left, right)
        wins[winner_id] += 1

    scored = sorted(
        ideas,
        key=lambda idea: (wins[idea.idea_id], _idea_base_score(idea)),
        reverse=True,
    )
    rankings: list[IdeaRanking] = []
    for idx, idea in enumerate(scored, start=1):
        pairwise_wins = wins[idea.idea_id]
        rankings.append(
            IdeaRanking(
                idea_id=idea.idea_id,
                rank=idx,
                score=round(min(10.0, _idea_base_score(idea) + pairwise_wins * 0.25), 2),
                rationale=(
                    "Won the most pairwise comparisons and remains well-grounded in evidence."
                    if idx == 1
                    else f"Won {pairwise_wins} pairwise comparison(s), but still trails the top idea on groundedness or testability."
                ),
            )
        )
    winner = rankings[0]
    return IdeaTournament(
        winner_idea_id=winner.idea_id,
        rankings=rankings,
        summary=(
            f"The top-ranked idea won {wins[winner.idea_id]} pairwise comparison(s) "
            "and currently offers the best balance of evidence grounding, testability, and practical scope."
        ),
    )


def run_idea_tournament_with_llm(topic: str, ideas: list[Idea], provider) -> IdeaTournament | None:
    if len(ideas) == 1:
        return _single_idea_tournament(ideas[0])

    pairwise_wins = {idea.idea_id: 0 for idea in ideas}
    pairwise_rationales: dict[str, list[str]] = {idea.idea_id: [] for idea in ideas}

    for left, right in combinations(ideas, 2):
        prompt = (
            f"{IDEA_PAIRWISE_PROMPT}\n\n"
            f"Topic: {topic}\n\n"
            f"IDEA A\n"
            f"ID: {left.idea_id}\n"
            f"Title: {left.title}\n"
            f"Hypothesis: {left.hypothesis}\n"
            f"Support IDs: {', '.join(left.supporting_evidence_ids)}\n"
            f"Critique score: {left.critique.score:.1f}\n"
            f"Weaknesses: {'; '.join(left.critique.weaknesses)}\n\n"
            f"IDEA B\n"
            f"ID: {right.idea_id}\n"
            f"Title: {right.title}\n"
            f"Hypothesis: {right.hypothesis}\n"
            f"Support IDs: {', '.join(right.supporting_evidence_ids)}\n"
            f"Critique score: {right.critique.score:.1f}\n"
            f"Weaknesses: {'; '.join(right.critique.weaknesses)}\n"
        )
        text = provider.generate_text(prompt, system_prompt=IDEA_PAIRWISE_PROMPT)
        winner_id = ""
        rationale = ""
        for line in text.splitlines():
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            normalized_key = key.strip().upper()
            if normalized_key == "WINNER":
                winner_id = value.strip()
            elif normalized_key == "RATIONALE":
                rationale = value.strip()
        if winner_id not in pairwise_wins:
            winner_id, rationale = _pairwise_preference(left, right)
        pairwise_wins[winner_id] += 1
        if rationale:
            pairwise_rationales[winner_id].append(rationale)

    prompt_lines = [IDEA_TOURNAMENT_PROMPT, "", f"Topic: {topic}", "Ideas:"]
    for idea in ideas:
        prompt_lines.extend(
            [
                f"- ID: {idea.idea_id}",
                f"  Title: {idea.title}",
                f"  Hypothesis: {idea.hypothesis}",
                f"  Support IDs: {', '.join(idea.supporting_evidence_ids)}",
                f"  Risks: {'; '.join(idea.risks)}",
                f"  Critique score: {idea.critique.score:.1f}" if idea.critique else "  Critique score: n/a",
                f"  Weaknesses: {'; '.join(idea.critique.weaknesses)}" if idea.critique else "  Weaknesses: n/a",
                f"  Pairwise wins: {pairwise_wins[idea.idea_id]}",
            ]
        )
    text = provider.generate_text("\n".join(prompt_lines), system_prompt=IDEA_TOURNAMENT_PROMPT)
    winner_id = ""
    summary = ""
    rankings: list[IdeaRanking] = []
    for line in text.splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        normalized_key = key.strip().upper()
        value = value.strip()
        if normalized_key == "WINNER":
            winner_id = value
        elif normalized_key == "SUMMARY":
            summary = value
        elif normalized_key == "RANKING":
            parts = [item.strip() for item in value.split("|")]
            if len(parts) >= 3:
                try:
                    score = float(parts[1])
                except ValueError:
                    score = 7.0
                rankings.append(
                    IdeaRanking(
                        idea_id=parts[0],
                        rank=len(rankings) + 1,
                        score=max(0.0, min(score, 10.0)),
                        rationale=parts[2],
                    )
                )

    if not rankings:
        return None

    rankings = sorted(
        rankings,
        key=lambda item: (pairwise_wins.get(item.idea_id, 0), item.score),
        reverse=True,
    )
    for idx, item in enumerate(rankings, start=1):
        item.rank = idx
        if pairwise_rationales.get(item.idea_id):
            pairwise_note = pairwise_rationales[item.idea_id][0]
            item.rationale = f"{item.rationale} Pairwise: {pairwise_note}" if item.rationale else pairwise_note

    if not winner_id or winner_id not in pairwise_wins:
        winner_id = rankings[0].idea_id

    return IdeaTournament(winner_idea_id=winner_id, rankings=rankings, summary=summary)
