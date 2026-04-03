"""Cross-paper synthesis for multi-paper review bundles."""

from __future__ import annotations

from collections import defaultdict

from litspark.core.models import CrossPaperSynthesis, MethodComparisonRow, Paper, SynthesisPoint


def _paper_evidence_index(papers: list[Paper], evidence_cards) -> dict[str, list]:
    grouped: dict[str, list] = defaultdict(list)
    valid_ids = {paper.paper_id for paper in papers}
    for card in evidence_cards:
        if card.paper_id in valid_ids:
            grouped[card.paper_id].append(card)
    return grouped


def _first_card_summary(cards, kind: str) -> str:
    for card in cards:
        if card.kind == kind:
            return card.summary
    return "Not surfaced yet."


def build_cross_paper_synthesis(papers: list[Paper], evidence_cards) -> CrossPaperSynthesis | None:
    if len(papers) <= 1:
        return None

    by_paper = _paper_evidence_index(papers, evidence_cards)
    consensus: list[SynthesisPoint] = []
    conflicts: list[SynthesisPoint] = []
    open_questions: list[SynthesisPoint] = []
    method_table: list[MethodComparisonRow] = []

    method_signals: list[tuple[str, str, str]] = []
    limitation_signals: list[tuple[str, str, str]] = []
    result_signals: list[tuple[str, str, str]] = []

    for paper in papers:
        cards = by_paper.get(paper.paper_id, [])
        method_signal = _first_card_summary(cards, "method")
        result_signal = _first_card_summary(cards, "result")
        limitation_signal = _first_card_summary(cards, "limitation")
        method_table.append(
            MethodComparisonRow(
                paper_title=paper.title,
                method_signal=method_signal,
                result_signal=result_signal,
                limitation_signal=limitation_signal,
            )
        )
        method_signals.append((paper.title, method_signal, next((card.card_id for card in cards if card.kind == "method"), "")))
        limitation_signals.append((paper.title, limitation_signal, next((card.card_id for card in cards if card.kind == "limitation"), "")))
        result_signals.append((paper.title, result_signal, next((card.card_id for card in cards if card.kind == "result"), "")))

    consensus.append(
        SynthesisPoint(
            label="Shared method pattern",
            summary="Most papers foreground a concrete method or workflow signal rather than only broad claims.",
            evidence_ids=[item[2] for item in method_signals if item[2]],
            paper_titles=[item[0] for item in method_signals if item[1] != "Not surfaced yet."],
        )
    )
    consensus.append(
        SynthesisPoint(
            label="Recurring limitations",
            summary="Limitations appear across papers, which makes them good seeds for grounded ideation and follow-up experiments.",
            evidence_ids=[item[2] for item in limitation_signals if item[2]],
            paper_titles=[item[0] for item in limitation_signals if item[1] != "Not surfaced yet."],
        )
    )

    if len({item[1] for item in method_signals if item[1] != "Not surfaced yet."}) > 1:
        conflicts.append(
            SynthesisPoint(
                label="Method divergence",
                summary="The papers emphasize different method choices, so a synthesis thread should compare assumptions before combining claims.",
                evidence_ids=[item[2] for item in method_signals if item[2]],
                paper_titles=[item[0] for item in method_signals],
            )
        )

    if len({item[1] for item in result_signals if item[1] != "Not surfaced yet."}) > 1:
        conflicts.append(
            SynthesisPoint(
                label="Result mismatch",
                summary="Reported result signals differ across papers, suggesting either dataset mismatch or different evaluation setups.",
                evidence_ids=[item[2] for item in result_signals if item[2]],
                paper_titles=[item[0] for item in result_signals],
            )
        )

    open_questions.append(
        SynthesisPoint(
            label="What transfers across papers?",
            summary="A next step is to test which method signals survive across datasets, benchmarks, and evaluation conditions.",
            evidence_ids=[item[2] for item in result_signals if item[2]],
            paper_titles=[paper.title for paper in papers],
        )
    )

    return CrossPaperSynthesis(
        consensus=consensus,
        conflicts=conflicts,
        open_questions=open_questions,
        method_table=method_table,
    )
