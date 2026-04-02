from litspark.workflows.thread_builder import create_thread_from_text


def test_create_thread_from_text_returns_grounded_bundle():
    text = """
    We propose a lightweight memory-aware retrieval architecture for scientific reading.

    Our method improves evidence traceability by forcing every note to point back to a quote.

    However, the approach still struggles when source documents use inconsistent terminology.

    Results suggest stronger downstream idea quality, but the benchmark is still small.
    """

    bundle = create_thread_from_text(
        topic="scientific literature agents",
        title="Evidence Grounding for Research Agents",
        text=text,
        authors=["Test Author"],
        year=2026,
    )

    assert bundle.paper.title == "Evidence Grounding for Research Agents"
    assert bundle.thread.topic == "scientific literature agents"
    assert bundle.evidence_cards
    assert bundle.ideas
    assert bundle.tournament is not None
    assert bundle.tournament.rankings
    assert bundle.tournament.winner_idea_id in {idea.idea_id for idea in bundle.ideas}
    for idea in bundle.ideas:
        assert idea.supporting_evidence_ids
        assert idea.critique is not None
        assert 0.0 <= idea.critique.score <= 10.0
        assert "Revised" in idea.title
        assert "Revision focus" in idea.experiment_sketch
        assert idea.review_status == "pending"
