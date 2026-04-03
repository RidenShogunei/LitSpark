from litspark.services.arxiv_search import ArxivRateLimitError
from litspark.services.discovery import search_paper_candidates


def test_search_paper_candidates_merges_arxiv_and_crossref(monkeypatch):
    monkeypatch.setattr(
        "litspark.services.discovery.search_arxiv_papers",
        lambda query, max_results=4: [
            {
                "arxiv_id": "2501.00001",
                "title": "Grounded Agents",
                "summary": "A",
                "authors": ["Author A"],
                "published": "2026-01-01",
                "primary_category": "cs.AI",
                "source_url": "https://arxiv.org/abs/2501.00001",
            }
        ],
    )
    monkeypatch.setattr(
        "litspark.services.discovery.search_crossref_works",
        lambda query, max_results=4: [
            {
                "source": "crossref",
                "source_label": "Crossref",
                "import_kind": "doi",
                "import_value": "10.1000/example",
                "doi": "10.1000/example",
                "title": "Agent Evidence",
                "summary": "B",
                "authors": ["Author B"],
                "published": "2025",
                "primary_category": "Journal of Agents",
                "source_url": "https://doi.org/10.1000/example",
                "metadata": {},
            }
        ],
    )

    results = search_paper_candidates("agent evidence", max_results=6, source="all")

    assert len(results) == 2
    assert results[0]["source"] == "arxiv"
    assert results[0]["import_kind"] == "arxiv"
    assert results[1]["source"] == "crossref"
    assert results[1]["import_kind"] == "doi"


def test_search_paper_candidates_falls_back_when_arxiv_rate_limited(monkeypatch):
    def fake_arxiv(query, max_results=4):
        raise ArxivRateLimitError("rate limited")

    monkeypatch.setattr("litspark.services.discovery.search_arxiv_papers", fake_arxiv)
    monkeypatch.setattr(
        "litspark.services.discovery.search_crossref_works",
        lambda query, max_results=4: [
            {
                "source": "crossref",
                "source_label": "Crossref",
                "import_kind": "doi",
                "import_value": "10.1000/example",
                "doi": "10.1000/example",
                "title": "Fallback Paper",
                "summary": "Fallback summary",
                "authors": ["Author B"],
                "published": "2025",
                "primary_category": "Journal of Agents",
                "source_url": "https://doi.org/10.1000/example",
                "metadata": {},
            }
        ],
    )

    results = search_paper_candidates("agent evidence", max_results=6, source="all")

    assert len(results) == 1
    assert results[0]["source"] == "crossref"
