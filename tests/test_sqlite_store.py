from litspark.db.sqlite_store import load_bundle, save_bundle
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
