from litspark.api.app import bundle_response
from litspark.workflows.thread_builder import create_thread_from_text


def test_bundle_response_includes_winner_and_rankings():
    bundle = create_thread_from_text(
        topic="scientific agents",
        title="Notes",
        text=(
            "We propose a lightweight retrieval method for scientific reading.\n\n"
            "The method improves evidence traceability.\n\n"
            "A remaining limitation is benchmark size.\n\n"
            "Results suggest better grounded ideation."
        ),
        authors=["Test Author"],
        year=2026,
    )

    payload = bundle_response(bundle)

    assert payload["winner_idea"] is not None
    assert payload["ranked_ideas"]
    assert payload["winner_idea"]["rank"] == 1
    assert payload["winner_idea"]["idea"]["idea_id"] == payload["tournament"]["winner_idea_id"]
    assert "review_status" in payload["winner_idea"]
