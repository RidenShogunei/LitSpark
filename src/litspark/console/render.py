"""Rendering helpers for the console UI."""

from __future__ import annotations

import json

from rich.console import Console
from rich.panel import Panel
from rich.table import Table


def _format_metadata_value(value: object) -> str:
    if value is None:
        return "-"
    if isinstance(value, list):
        return ", ".join(str(item) for item in value) if value else "-"
    return str(value)


def render_summary(console: Console, bundle) -> None:
    summary = Table(show_header=True, header_style="bold cyan")
    summary.add_column("Field")
    summary.add_column("Value", overflow="fold")
    summary.add_row("Paper", bundle.paper.title)
    summary.add_row("Topic", bundle.thread.topic)
    summary.add_row("Source", bundle.paper.source_kind)
    summary.add_row("Evidence Cards", str(len(bundle.evidence_cards)))
    summary.add_row("Ideas", str(len(bundle.ideas)))
    summary.add_row("Winner", _winner_title(bundle) or "-")
    summary.add_row("Segments", str(len(bundle.paper.segments)))
    summary.add_row("Authors", ", ".join(bundle.paper.authors) or "-")
    summary.add_row("Year", str(bundle.paper.year) if bundle.paper.year else "-")
    summary.add_row("Abstract", bundle.paper.abstract or "-")
    if bundle.paper.source_url:
        summary.add_row("Source URL", bundle.paper.source_url)
    summary.add_row("Shortlisted", str(sum(1 for idea in bundle.ideas if idea.review_status == "shortlisted")))
    summary.add_row("Rejected", str(sum(1 for idea in bundle.ideas if idea.review_status == "rejected")))
    for key in ("doi", "journal", "primary_category", "categories", "publisher", "citation_count", "reference_count", "updated"):
        if key in bundle.paper.metadata:
            summary.add_row(key.replace("_", " ").title(), _format_metadata_value(bundle.paper.metadata.get(key)))
    console.print(Panel(summary, title="LitSpark Summary", border_style="cyan"))
    if bundle.tournament:
        winner = next((idea for idea in bundle.ideas if idea.idea_id == bundle.tournament.winner_idea_id), None)
        if winner is not None:
            render_winner_banner(console, winner, bundle.tournament.summary)


def _winner_title(bundle) -> str | None:
    if not bundle.tournament:
        return None
    ideas_by_id = {idea.idea_id: idea for idea in bundle.ideas}
    winner = ideas_by_id.get(bundle.tournament.winner_idea_id)
    return winner.title if winner else bundle.tournament.winner_idea_id


def render_evidence(console: Console, bundle, limit: int | None = None) -> None:
    evidence_table = Table(title="Evidence Cards", show_lines=True)
    evidence_table.add_column("#", style="dim", width=4)
    evidence_table.add_column("Kind", style="magenta", width=12)
    evidence_table.add_column("Section", style="cyan", width=20, overflow="fold")
    evidence_table.add_column("Page", width=6)
    evidence_table.add_column("Summary", overflow="fold")
    cards = bundle.evidence_cards[:limit] if limit else bundle.evidence_cards
    for idx, card in enumerate(cards, start=1):
        citation = card.citations[0] if card.citations else None
        evidence_table.add_row(
            str(idx),
            card.kind,
            citation.section if citation else "unknown",
            str(citation.page) if citation and citation.page else "-",
            card.summary,
        )
    console.print(evidence_table)


def render_evidence_detail(console: Console, bundle, index: int) -> None:
    if index < 1 or index > len(bundle.evidence_cards):
        console.print(f"[red]Evidence index out of range:[/red] {index}")
        return
    card = bundle.evidence_cards[index - 1]
    citation = card.citations[0] if card.citations else None
    detail = Table(show_header=False, box=None)
    detail.add_column("Field", style="bold cyan", width=14)
    detail.add_column("Value", overflow="fold")
    detail.add_row("Card ID", card.card_id)
    detail.add_row("Kind", card.kind)
    detail.add_row("Summary", card.summary)
    detail.add_row("Section", citation.section if citation else "unknown")
    detail.add_row("Page", str(citation.page) if citation and citation.page else "-")
    detail.add_row("Quote", citation.quote if citation else "-")
    console.print(Panel(detail, title=f"Evidence Detail #{index}", border_style="magenta"))


def render_winner_banner(console: Console, idea, summary: str = "") -> None:
    banner = Table(show_header=False, box=None)
    banner.add_column("Field", style="bold yellow", width=12)
    banner.add_column("Value", overflow="fold")
    banner.add_row("Winner", idea.title)
    banner.add_row("Score", f"{idea.critique.score:.1f}" if idea.critique else "-")
    banner.add_row("Status", idea.review_status)
    if summary:
        banner.add_row("Summary", summary)
    console.print(Panel(banner, title="Current Winner", border_style="yellow"))


def render_ideas(console: Console, bundle, status_filter: str | None = None) -> None:
    idea_table = Table(title="Grounded Ideas", show_lines=True)
    idea_table.add_column("#", style="dim", width=4)
    idea_table.add_column("Title", style="green", width=28, overflow="fold")
    idea_table.add_column("Score", width=7)
    idea_table.add_column("Status", width=12)
    idea_table.add_column("Hypothesis", overflow="fold")
    idea_table.add_column("Revision", width=28, overflow="fold")
    idea_table.add_column("Support", width=24, overflow="fold")
    for idx, idea in enumerate(bundle.ideas, start=1):
        if status_filter and idea.review_status != status_filter:
            continue
        ranking = None
        if bundle.tournament:
            ranking = next((item for item in bundle.tournament.rankings if item.idea_id == idea.idea_id), None)
        idea_table.add_row(
            str(idx),
            f"{idea.title} {'[Winner]' if ranking and ranking.rank == 1 else ''}".strip(),
            f"{ranking.score:.1f}" if ranking else (f"{idea.critique.score:.1f}" if idea.critique else "-"),
            idea.review_status,
            idea.hypothesis,
            idea.critique.revision_note if idea.critique else "-",
            ", ".join(idea.supporting_evidence_ids) or "-",
        )
    console.print(idea_table)
    if bundle.tournament and bundle.tournament.summary:
        console.print(Panel(bundle.tournament.summary, title="Tournament Summary", border_style="blue"))


def render_tournament(console: Console, bundle) -> None:
    if not bundle.tournament:
        console.print("[yellow]No tournament data available.[/yellow]")
        return
    ideas_by_id = {idea.idea_id: idea for idea in bundle.ideas}
    table = Table(title="Idea Tournament", show_lines=True)
    table.add_column("Rank", width=6)
    table.add_column("Idea", style="yellow", width=30, overflow="fold")
    table.add_column("Score", width=7)
    table.add_column("Status", width=12)
    table.add_column("Rationale", overflow="fold")
    for ranking in bundle.tournament.rankings:
        idea = ideas_by_id.get(ranking.idea_id)
        table.add_row(
            str(ranking.rank),
            idea.title if idea else ranking.idea_id,
            f"{ranking.score:.1f}",
            idea.review_status if idea else "-",
            ranking.rationale,
        )
    console.print(table)


def render_idea_detail(console: Console, bundle, index: int) -> None:
    if index < 1 or index > len(bundle.ideas):
        console.print(f"[red]Idea index out of range:[/red] {index}")
        return
    idea = bundle.ideas[index - 1]
    detail = Table(show_header=False, box=None)
    detail.add_column("Field", style="bold green", width=14)
    detail.add_column("Value", overflow="fold")
    detail.add_row("Idea ID", idea.idea_id)
    detail.add_row("Title", idea.title)
    detail.add_row("Hypothesis", idea.hypothesis)
    detail.add_row("Novelty", idea.novelty_reason)
    detail.add_row("Experiment", idea.experiment_sketch)
    detail.add_row("Support", ", ".join(idea.supporting_evidence_ids) or "-")
    detail.add_row("Status", idea.review_status)
    detail.add_row("Review Note", idea.review_note or "-")
    if idea.critique:
        detail.add_row("Score", f"{idea.critique.score:.1f}")
        detail.add_row("Strengths", " | ".join(idea.critique.strengths) or "-")
        detail.add_row("Weaknesses", " | ".join(idea.critique.weaknesses) or "-")
        detail.add_row("Revision", idea.critique.revision_note or "-")
    console.print(Panel(detail, title=f"Idea Detail #{index}", border_style="green"))


def render_raw_json(console: Console, bundle) -> None:
    console.print(
        Panel(
            json.dumps(bundle.model_dump(), ensure_ascii=False, indent=2),
            title="Raw JSON",
            border_style="yellow",
        )
    )


def render_saved_bundles(console: Console, rows) -> None:
    table = Table(title="Saved Threads", show_lines=True)
    table.add_column("#", style="dim", width=4)
    table.add_column("Thread ID", style="cyan", overflow="fold")
    table.add_column("Topic", style="green", overflow="fold")
    table.add_column("Paper", overflow="fold")
    table.add_column("Source", width=10)
    table.add_column("Created", width=20)
    for idx, row in enumerate(rows, start=1):
        table.add_row(
            str(idx),
            row["thread_id"],
            row["topic"],
            row["paper_title"],
            row["source_kind"],
            row["created_at"],
        )
    console.print(table)
