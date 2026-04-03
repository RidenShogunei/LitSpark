from litspark.web.ui import (
    apply_idea_review,
    render_dashboard_page,
    render_history_page,
    render_papers_page,
    render_review_page,
    render_settings_page,
)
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


def test_render_dashboard_page_includes_pipeline_sections():
    bundle = create_thread_from_text(
        topic="scientific agents",
        title="Notes",
        text="We propose a retrieval method.\n\nIt improves traceability.\n\nA limitation is benchmark size.\n\nResults suggest better ideation.",
    )
    html = render_dashboard_page(
        saved_rows=[{"thread_id": bundle.thread.thread_id, "topic": bundle.thread.topic, "paper_title": bundle.paper.title, "source_kind": bundle.paper.source_kind, "created_at": "2026-04-02 10:00:00"}],
        provider={"source": "saved settings", "model": "claude-test"},
        recent_bundle=bundle,
    )

    assert "Split the work" in html
    assert "Open Papers" in html
    assert "Open review" in html


def test_render_papers_page_includes_agent_collect_and_manual_add():
    html = render_papers_page(
        saved_rows=[],
        search_query="multimodal hallucination",
        search_results=[
            {
                "source_label": "arXiv",
                "import_kind": "arxiv",
                "import_value": "2501.00001",
                "title": "Grounded multimodal agents",
                "summary": "A paper summary.",
                "authors": ["Ada"],
                "published": "2026-01-01",
                "primary_category": "cs.AI",
                "source_url": "https://arxiv.org/abs/2501.00001",
                "relevance_score": 0.72,
                "why_found": "Matched topic tokens",
            }
        ],
        topic_hint="vlm reliability",
        source_filter="all",
    )

    assert "Agent Collect" in html
    assert "Manual Add" in html
    assert "Run Collection Pipeline" in html
    assert "All sources" in html
    assert "Bulk Import Metadata" in html
    assert "Expand network" in html
    assert "Build One Combined Review" in html


def test_render_review_page_includes_review_sections():
    bundle = create_thread_from_text(
        topic="scientific agents",
        title="Notes",
        text="We propose a retrieval method.\n\nIt improves traceability.\n\nA limitation is benchmark size.\n\nResults suggest better ideation.",
    )
    html = render_review_page(
        saved_rows=[{"thread_id": bundle.thread.thread_id, "topic": bundle.thread.topic, "paper_title": bundle.paper.title, "source_kind": bundle.paper.source_kind, "created_at": "2026-04-02 10:00:00"}],
        current_bundle=bundle,
        current_thread_id=bundle.thread.thread_id,
    )

    assert "Winner Focus" in html
    assert "Cross-Paper Synthesis" not in html
    assert "Pairwise Tournament" in html
    assert "Idea Screening" in html
    assert "refreshWorkspace" in html


def test_render_history_page_includes_sessions_and_jobs():
    html = render_history_page(
        sessions=[{"session_id": "session-1", "topic": "scientific agents", "source": "all", "rounds": 3, "created_at": "2026-04-03"}],
        jobs=[{"job_id": "job-1", "kind": "collection", "status": "completed", "message": "done", "updated_at": "2026-04-03", "error_text": ""}],
        saved_rows=[],
    )

    assert "Track collection sessions" in html
    assert "Background Jobs" in html
    assert "Retry" in html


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

    assert "Configure provider access once." in html
    assert "saved settings" in html
    assert "claude-test" in html
