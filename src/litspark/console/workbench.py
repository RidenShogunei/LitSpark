"""Interactive console workbench."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt

from litspark.core.models import ThreadBundle
from litspark.console.render import (
    render_evidence,
    render_evidence_detail,
    render_idea_detail,
    render_ideas,
    render_raw_json,
    render_saved_bundles,
    render_summary,
    render_tournament,
)
from litspark.console.store import persist_bundle
from litspark.db.sqlite_store import list_saved_bundles, load_bundle


def _resolve_history_target(rows, raw_target: str) -> str:
    if raw_target.isdigit():
        index = int(raw_target)
        if 1 <= index <= len(rows):
            return str(rows[index - 1]["thread_id"])
    return raw_target


def _open_saved_bundle(console: Console, db_path: str | None = None) -> ThreadBundle | None:
    rows = list_saved_bundles(db_path)
    render_saved_bundles(console, rows)
    if not rows:
        return None
    raw_target = Prompt.ask("Thread number or thread_id", default="1")
    thread_id = _resolve_history_target(rows, raw_target)
    loaded = load_bundle(thread_id, db_path)
    if loaded is None:
        console.print(f"[red]Saved thread not found:[/red] {thread_id}")
        return None
    bundle = ThreadBundle.model_validate(loaded)
    console.print(f"[green]Opened thread[/green] {bundle.thread.thread_id}")
    return bundle


def run_workbench(console: Console, bundle: ThreadBundle, db_path: str | None = None) -> None:
    console.print(
        Panel(
            "LitSpark Workbench\n"
            "Commands: [b]summary[/b], [b]evidence[/b], [b]detail[/b], [b]ideas[/b], [b]idea-detail[/b], [b]tournament[/b], [b]filter[/b], [b]shortlist[/b], [b]reject[/b], [b]reset[/b], [b]json[/b], [b]save[/b], [b]history[/b], [b]open[/b], [b]quit[/b]",
            border_style="blue",
        )
    )
    render_summary(console, bundle)

    while True:
        command = Prompt.ask(
            "[bold cyan]litspark[/bold cyan]",
            choices=["summary", "evidence", "detail", "ideas", "idea-detail", "tournament", "filter", "shortlist", "reject", "reset", "json", "save", "history", "open", "quit"],
            default="summary",
        )
        if command == "summary":
            render_summary(console, bundle)
        elif command == "evidence":
            render_evidence(console, bundle)
        elif command == "detail":
            raw_index = Prompt.ask("Evidence number", default="1")
            try:
                render_evidence_detail(console, bundle, int(raw_index))
            except ValueError:
                console.print(f"[red]Invalid evidence number:[/red] {raw_index}")
        elif command == "ideas":
            render_ideas(console, bundle)
        elif command == "idea-detail":
            raw_index = Prompt.ask("Idea number", default="1")
            try:
                render_idea_detail(console, bundle, int(raw_index))
            except ValueError:
                console.print(f"[red]Invalid idea number:[/red] {raw_index}")
        elif command == "tournament":
            render_tournament(console, bundle)
        elif command == "filter":
            status = Prompt.ask("Filter ideas by status", choices=["pending", "shortlisted", "rejected"], default="pending")
            render_ideas(console, bundle, status_filter=status)
        elif command in {"shortlist", "reject", "reset"}:
            raw_index = Prompt.ask("Idea number", default="1")
            try:
                index = int(raw_index)
            except ValueError:
                console.print(f"[red]Invalid idea number:[/red] {raw_index}")
                continue
            if index < 1 or index > len(bundle.ideas):
                console.print(f"[red]Idea index out of range:[/red] {index}")
                continue
            idea = bundle.ideas[index - 1]
            if command == "reset":
                idea.review_status = "pending"
                idea.review_note = ""
            else:
                idea.review_status = "shortlisted" if command == "shortlist" else "rejected"
                note = Prompt.ask("Review note", default=idea.review_note or "")
                idea.review_note = note
            render_idea_detail(console, bundle, index)
        elif command == "json":
            render_raw_json(console, bundle)
        elif command == "save":
            json_path, sqlite_path = persist_bundle(bundle, db_path=db_path)
            console.print(f"[green]Saved JSON to[/green] {json_path}")
            console.print(f"[green]Saved SQLite snapshot to[/green] {sqlite_path}")
        elif command == "history":
            rows = list_saved_bundles(db_path)
            render_saved_bundles(console, rows)
            if rows and Prompt.ask("Open one now?", choices=["y", "n"], default="n") == "y":
                loaded_bundle = _open_saved_bundle(console, db_path)
                if loaded_bundle is not None:
                    bundle = loaded_bundle
                    render_summary(console, bundle)
        elif command == "open":
            loaded_bundle = _open_saved_bundle(console, db_path)
            if loaded_bundle is not None:
                bundle = loaded_bundle
                render_summary(console, bundle)
        else:
            console.print("[bold]Bye.[/bold]")
            return
