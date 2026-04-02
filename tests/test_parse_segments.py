from litspark.services.parse import build_segments_from_text, looks_like_section_heading


def test_detects_simple_section_heading():
    assert looks_like_section_heading("1 Introduction")
    assert looks_like_section_heading("Related Work")


def test_build_segments_tracks_section():
    raw_text = "\n\n".join(
        [
            "1 Introduction",
            "This is the opening paragraph.",
            "Related Work",
            "This paragraph describes prior work.",
        ]
    )
    segments = build_segments_from_text(raw_text, paper_id="paper-test")
    assert len(segments) == 2
    assert segments[0].section == "1 Introduction"
    assert segments[1].section == "Related Work"
