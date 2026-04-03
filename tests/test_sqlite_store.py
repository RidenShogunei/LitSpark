from litspark.core.models import BackgroundJobStatus, CollectionSession
from litspark.db.sqlite_store import (
    load_bundle,
    load_collection_session,
    load_job_status,
    save_bundle,
    save_collection_session,
    save_job_status,
)
from litspark.workflows.thread_builder import create_thread_from_text


def test_save_and_load_bundle_roundtrip(tmp_path):
    bundle = create_thread_from_text(
        topic="retrieval agents",
        title="Evidence Notes",
        text="1 Intro\n\nWe propose a method.\n\nIt improves retrieval quality.",
    )
    bundle.ideas[0].review_status = "shortlisted"
    bundle.ideas[0].review_note = "Best tradeoff between scope and evidence."
    db_path = tmp_path / "litspark.db"
    saved_path = save_bundle(bundle, str(db_path))
    assert saved_path.exists()

    loaded = load_bundle(bundle.thread.thread_id, str(db_path))
    assert loaded is not None
    assert loaded["thread"]["thread_id"] == bundle.thread.thread_id
    assert loaded["paper"]["title"] == "Evidence Notes"
    assert loaded["tournament"]["winner_idea_id"] == bundle.tournament.winner_idea_id
    assert loaded["ideas"][0]["review_status"] == "shortlisted"
    assert loaded["ideas"][0]["review_note"] == "Best tradeoff between scope and evidence."


def test_save_collection_session_and_job_status(tmp_path):
    db_path = tmp_path / "litspark.db"
    session = CollectionSession(
        session_id="session-test",
        topic="scientific agents",
        source="all",
        rounds=3,
        query_plan=[
            {"source": "arxiv", "purpose": "broad discovery", "query": "scientific agents"},
            {"source": "crossref", "purpose": "review", "query": "scientific agents survey"},
        ],
        candidates=[{"title": "Paper One"}],
    )
    save_collection_session(session, str(db_path))
    loaded_session = load_collection_session("session-test", str(db_path))
    assert loaded_session is not None
    assert loaded_session["topic"] == "scientific agents"

    job = BackgroundJobStatus(
        job_id="job-test",
        kind="collection",
        status="completed",
        progress=1.0,
        message="done",
        result={"session_id": "session-test"},
    )
    save_job_status(job, str(db_path))
    loaded_job = load_job_status("job-test", str(db_path))
    assert loaded_job is not None
    assert loaded_job["status"] == "completed"
    assert loaded_job["result"]["session_id"] == "session-test"
