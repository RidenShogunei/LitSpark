from argparse import Namespace

from litspark.console.app import build_parser, build_bundle_from_args
from litspark.console.store import persist_bundle
from litspark.console.workbench import _resolve_history_target


def test_parser_includes_workbench_command():
    parser = build_parser()
    args = parser.parse_args(["workbench", "--topic", "agent papers", "--source-kind", "text", "--title", "Notes", "--file", "README.md"])
    assert args.command == "workbench"
    assert args.source_kind == "text"


def test_parser_includes_open_thread_command():
    parser = build_parser()
    args = parser.parse_args(["open-thread", "--thread-id", "thread-123"])
    assert args.command == "open-thread"
    assert args.thread_id == "thread-123"


def test_build_bundle_from_text_args(tmp_path):
    source = tmp_path / "notes.txt"
    source.write_text("1 Intro\n\nWe propose a method.\n\nIt improves results.", encoding="utf-8")
    args = Namespace(command="from-text", topic="agent papers", title="Notes", file=str(source))
    bundle = build_bundle_from_args(args)
    assert bundle.paper.title == "Notes"
    assert bundle.thread.topic == "agent papers"


def test_persist_bundle_writes_json_and_sqlite(tmp_path):
    source = tmp_path / "notes.txt"
    source.write_text("1 Intro\n\nWe propose a method.\n\nIt improves results.", encoding="utf-8")
    args = Namespace(command="from-text", topic="agent papers", title="Notes", file=str(source))
    bundle = build_bundle_from_args(args)
    json_path, sqlite_path = persist_bundle(
        bundle,
        json_output_path=str(tmp_path / "bundle.json"),
        db_path=str(tmp_path / "bundle.db"),
    )
    assert json_path.exists()
    assert sqlite_path.exists()


def test_build_bundle_from_open_thread_args(tmp_path):
    source = tmp_path / "notes.txt"
    source.write_text("1 Intro\n\nWe propose a method.\n\nIt improves results.", encoding="utf-8")
    bundle = build_bundle_from_args(
        Namespace(command="from-text", topic="agent papers", title="Notes", file=str(source))
    )
    persist_bundle(bundle, db_path=str(tmp_path / "bundle.db"))
    reopened = build_bundle_from_args(
        Namespace(command="open-thread", thread_id=bundle.thread.thread_id, db_path=str(tmp_path / "bundle.db"))
    )
    assert reopened.thread.thread_id == bundle.thread.thread_id
    assert reopened.ideas[0].critique is not None


def test_resolve_history_target_supports_numeric_selection():
    rows = [{"thread_id": "thread-a"}, {"thread_id": "thread-b"}]
    assert _resolve_history_target(rows, "2") == "thread-b"
    assert _resolve_history_target(rows, "thread-a") == "thread-a"
