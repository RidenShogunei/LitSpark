from pathlib import Path

from litspark.services.arxiv_ingest import ingest_arxiv_source
from litspark.services.doi_ingest import ingest_doi_source
from litspark.services.ingest import ingest_text_source
from litspark.services.pdf_ingest import ingest_pdf_source


def test_ingest_text_source_sets_source_kind():
    paper = ingest_text_source(title="T", raw_text="Abstract line\n\nBody text", source_kind="text")
    assert paper.source_kind == "text"
    assert paper.segments
    assert paper.segments[0].paper_id == paper.paper_id


def test_ingest_text_source_preserves_explicit_abstract():
    paper = ingest_text_source(
        title="T",
        raw_text="Title line\n\nBody text",
        abstract="Real abstract",
        source_kind="text",
    )
    assert paper.abstract == "Real abstract"


def test_pdf_ingest_raises_for_missing_pdf(tmp_path: Path):
    missing = tmp_path / "missing.pdf"
    try:
        ingest_pdf_source(str(missing))
    except Exception as exc:
        assert isinstance(exc, FileNotFoundError | ValueError)


def test_doi_ingest_extracts_metadata(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "message": {
                    "title": ["Evidence Grounding"],
                    "subtitle": ["A Structured Review"],
                    "abstract": "<jats:p>Structured abstract text.</jats:p>",
                    "author": [{"given": "Ada", "family": "Lovelace"}],
                    "issued": {"date-parts": [[2024, 5, 2]]},
                    "published-online": {"date-parts": [[2024, 4, 20]]},
                    "container-title": ["Journal of Agents"],
                    "subject": ["AI", "Science"],
                    "publisher": "Crossref Press",
                    "type": "journal-article",
                    "language": "en",
                    "reference-count": 12,
                    "is-referenced-by-count": 7,
                    "license": [{"URL": "https://example.com/license"}],
                    "URL": "https://doi.org/10.1000/test",
                }
            }

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def get(self, url):
            return FakeResponse()

    monkeypatch.setattr("litspark.services.doi_ingest.httpx.Client", FakeClient)
    paper = ingest_doi_source("10.1000/test")
    assert paper.abstract == "Structured abstract text."
    assert paper.metadata["journal"] == "Journal of Agents"
    assert paper.metadata["citation_count"] == 7
    assert paper.metadata["license_urls"] == ["https://example.com/license"]


def test_arxiv_ingest_extracts_metadata(monkeypatch):
    xml_text = """
    <feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
      <entry>
        <id>http://arxiv.org/abs/2501.00001v1</id>
        <updated>2025-01-03T00:00:00Z</updated>
        <published>2025-01-01T00:00:00Z</published>
        <title>Evidence Agents</title>
        <summary>Summary text from arXiv.</summary>
        <author><name>Jane Doe</name></author>
        <arxiv:comment>Accepted at TestConf</arxiv:comment>
        <arxiv:journal_ref>Test Journal 2025</arxiv:journal_ref>
        <arxiv:doi>10.1000/arxiv-test</arxiv:doi>
        <link title="pdf" href="http://arxiv.org/pdf/2501.00001v1"/>
        <category term="cs.AI"/>
        <category term="cs.CL"/>
        <arxiv:primary_category term="cs.AI"/>
      </entry>
    </feed>
    """

    class FakeResponse:
        text = xml_text

        def raise_for_status(self):
            return None

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def get(self, url, params=None):
            return FakeResponse()

    monkeypatch.setattr("litspark.services.arxiv_ingest.httpx.Client", FakeClient)
    paper = ingest_arxiv_source("2501.00001")
    assert paper.abstract == "Summary text from arXiv."
    assert paper.metadata["primary_category"] == "cs.AI"
    assert paper.metadata["comment"] == "Accepted at TestConf"
    assert paper.metadata["doi"] == "10.1000/arxiv-test"
