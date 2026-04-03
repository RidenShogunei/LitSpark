from litspark.services.ingest import ingest_text_source
from litspark.workflows.thread_builder import create_thread_from_papers


def test_create_thread_from_papers_builds_combined_bundle():
    paper_one = ingest_text_source(
        title="Paper One",
        raw_text="We propose a method.\n\nIt improves evidence tracing.",
        source_kind="text",
    )
    paper_two = ingest_text_source(
        title="Paper Two",
        raw_text="A limitation remains.\n\nResults improve grounding.",
        source_kind="text",
    )

    bundle = create_thread_from_papers(topic="scientific agents", papers=[paper_one, paper_two])

    assert len(bundle.papers) == 2
    assert len(bundle.thread.papers) == 2
    assert bundle.paper.metadata["paper_count"] == 2
    assert bundle.evidence_cards
    assert bundle.ideas
    assert bundle.synthesis is not None
    assert bundle.synthesis.consensus
    assert bundle.synthesis.method_table
