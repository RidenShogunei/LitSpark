from litspark.web.ui import apply_idea_review, render_lab_page, render_settings_page
from litspark.workflows.thread_builder import create_thread_from_text


def test_apply_idea_review_updates_status_and_note():
    bundle = create_thread_from_text(
        topic="scientific agents",
        title="Notes",
        text="We propose a retrieval method.\n\nIt improves traceability.\n\nA limitation is benchmark size.\n\nResults suggest better ideation.",
    )

    updated = apply_idea_review(
        bundle,
        idea_id=bundle.ideas[0].idea_id,
        status="shortlisted",
        note="Most testable idea.",
    )

    assert updated.ideas[0].review_status == "shortlisted"
    assert updated.ideas[0].review_note == "Most testable idea."


def test_render_lab_page_includes_lab_sections():
    bundle = create_thread_from_text(
        topic="scientific agents",
        title="Notes",
        text="We propose a retrieval method.\n\nIt improves traceability.\n\nA limitation is benchmark size.\n\nResults suggest better ideation.",
    )
    html = render_lab_page(
        saved_rows=[{"thread_id": bundle.thread.thread_id, "topic": bundle.thread.topic, "paper_title": bundle.paper.title, "source_kind": bundle.paper.source_kind, "created_at": "2026-04-02 10:00:00"}],
        current_bundle=bundle,
        current_thread_id=bundle.thread.thread_id,
    )

    assert "LitSpark Lab" in html
    assert "Pairwise Tournament" in html
    assert "Idea Screening" in html


def test_render_settings_page_includes_provider_status():
    html = render_settings_page(
        settings={
            "anthropic_base_url": "https://example.test",
            "anthropic_api_key": "secret-key",
            "anthropic_model": "claude-test",
        },
        status={
            "configured": True,
            "source": "saved settings",
            "base_url": "https://example.test",
            "model": "claude-test",
            "has_key": True,
        },
        message="Settings saved",
    )

    assert "Provider settings" in html
    assert "saved settings" in html
    assert "claude-test" in html
