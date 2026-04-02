"""Rich-based console entrypoint for LitSpark.

This is intentionally lightweight for now: a polished terminal dashboard that can
grow into a full interactive TUI without forcing that complexity into the API
layer first.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from rich.console import Console

from litspark.core.models import ThreadBundle
from litspark.console.render import render_evidence, render_ideas, render_raw_json, render_summary
from litspark.console.store import persist_bundle
from litspark.console.workbench import run_workbench
from litspark.db.sqlite_store import load_bundle
from litspark.workflows.thread_builder import (
    create_thread_from_arxiv,
    create_thread_from_doi,
    create_thread_from_pdf,
    create_thread_from_text,
)


console = Console()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="litspark", description="Evidence-first research agent")
    subparsers = parser.add_subparsers(dest="command", required=True)

    text_parser = subparsers.add_parser("from-text")
    text_parser.add_argument("--topic", required=True)
    text_parser.add_argument("--title", required=True)
    text_parser.add_argument("--file", required=True)
    text_parser.add_argument("--workbench", action="store_true")
    text_parser.add_argument("--save-json")
    text_parser.add_argument("--save-db", action="store_true")

    doi_parser = subparsers.add_parser("from-doi")
    doi_parser.add_argument("--topic", required=True)
    doi_parser.add_argument("--doi", required=True)
    doi_parser.add_argument("--workbench", action="store_true")
    doi_parser.add_argument("--save-json")
    doi_parser.add_argument("--save-db", action="store_true")

    arxiv_parser = subparsers.add_parser("from-arxiv")
    arxiv_parser.add_argument("--topic", required=True)
    arxiv_parser.add_argument("--arxiv-id", required=True)
    arxiv_parser.add_argument("--workbench", action="store_true")
    arxiv_parser.add_argument("--save-json")
    arxiv_parser.add_argument("--save-db", action="store_true")

    pdf_parser = subparsers.add_parser("from-pdf")
    pdf_parser.add_argument("--topic", required=True)
    pdf_parser.add_argument("--pdf-path", required=True)
    pdf_parser.add_argument("--workbench", action="store_true")
    pdf_parser.add_argument("--save-json")
    pdf_parser.add_argument("--save-db", action="store_true")

    open_parser = subparsers.add_parser("open-thread")
    open_parser.add_argument("--thread-id", required=True)
    open_parser.add_argument("--db-path")
    open_parser.add_argument("--workbench", action="store_true")

    workbench_parser = subparsers.add_parser("workbench")
    workbench_parser.add_argument("--topic", required=True)
    workbench_parser.add_argument("--source-kind", required=True, choices=["text", "doi", "arxiv", "pdf"])
    workbench_parser.add_argument("--title")
    workbench_parser.add_argument("--file")
    workbench_parser.add_argument("--doi")
    workbench_parser.add_argument("--arxiv-id")
    workbench_parser.add_argument("--pdf-path")
    workbench_parser.add_argument("--db-path")

    return parser


def render_bundle(bundle) -> None:
    render_summary(console, bundle)
    render_evidence(console, bundle, limit=6)
    render_ideas(console, bundle)


def build_bundle_from_args(args):
    if args.command == "from-text":
        text = Path(args.file).read_text(encoding="utf-8")
        return create_thread_from_text(topic=args.topic, title=args.title, text=text)
    if args.command == "from-doi":
        return create_thread_from_doi(topic=args.topic, doi=args.doi)
    if args.command == "from-arxiv":
        return create_thread_from_arxiv(topic=args.topic, arxiv_id=args.arxiv_id)
    if args.command == "from-pdf":
        return create_thread_from_pdf(topic=args.topic, pdf_path=args.pdf_path)
    if args.command == "open-thread":
        loaded = load_bundle(args.thread_id, getattr(args, "db_path", None))
        if loaded is None:
            raise SystemExit(f"Saved thread not found: {args.thread_id}")
        return ThreadBundle.model_validate(loaded)

    if args.source_kind == "text":
        if not args.file or not args.title:
            raise SystemExit("workbench --source-kind text requires --file and --title")
        text = Path(args.file).read_text(encoding="utf-8")
        return create_thread_from_text(topic=args.topic, title=args.title, text=text)
    if args.source_kind == "doi":
        if not args.doi:
            raise SystemExit("workbench --source-kind doi requires --doi")
        return create_thread_from_doi(topic=args.topic, doi=args.doi)
    if args.source_kind == "arxiv":
        if not args.arxiv_id:
            raise SystemExit("workbench --source-kind arxiv requires --arxiv-id")
        return create_thread_from_arxiv(topic=args.topic, arxiv_id=args.arxiv_id)
    if not args.pdf_path:
        raise SystemExit("workbench --source-kind pdf requires --pdf-path")
    return create_thread_from_pdf(topic=args.topic, pdf_path=args.pdf_path)


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    bundle = build_bundle_from_args(args)

    if getattr(args, "workbench", False) or args.command == "workbench":
        run_workbench(console, bundle, db_path=getattr(args, "db_path", None))
        return

    render_bundle(bundle)
    if getattr(args, "save_json", None) or getattr(args, "save_db", False):
        json_path, sqlite_path = persist_bundle(bundle, json_output_path=getattr(args, "save_json", None))
        console.print(f"[green]Saved JSON to[/green] {json_path}")
        console.print(f"[green]Saved SQLite snapshot to[/green] {sqlite_path}")
    render_raw_json(console, bundle)


if __name__ == "__main__":
    main()
