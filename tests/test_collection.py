from litspark.services.collection import collect_topic_candidates


def test_collect_topic_candidates_runs_rounds_and_expansion(monkeypatch):
    def fake_search(query, max_results=6, source="all"):
        return [
            {
                "source": "arxiv",
                "source_label": "arXiv",
                "import_kind": "arxiv",
                "import_value": f"id-{query}",
                "title": f"{query} for grounded scientific agents",
                "summary": "grounded scientific agents improve evidence tracing",
                "authors": ["A"],
                "published": "2026-01-01",
                "primary_category": "cs.AI",
                "source_url": "https://arxiv.org/abs/2501.00001",
                "doi": "",
            }
        ]

    def fake_expand(doi=None, title=None, max_results=4):
        return {
            "seed": {"title": title or doi},
            "references": [
                {
                    "source": "openalex",
                    "source_label": "OpenAlex",
                    "import_kind": "doi",
                    "import_value": "10.1000/ref",
                    "title": "Scientific agents benchmark",
                    "summary": "benchmark evidence for scientific agents",
                    "authors": ["B"],
                    "published": "2025",
                    "primary_category": "Journal",
                    "source_url": "https://doi.org/10.1000/ref",
                    "doi": "10.1000/ref",
                    "metadata": {"relation": "reference"},
                }
            ],
            "related": [],
        }

    monkeypatch.setattr("litspark.services.collection.search_paper_candidates", fake_search)
    monkeypatch.setattr("litspark.services.collection.expand_paper_network", fake_expand)

    payload = collect_topic_candidates(
        "scientific agents",
        rounds=3,
        source="all",
        per_round=2,
        min_score=0.1,
        include_expansion=True,
    )

    assert payload["rounds"] == 3
    assert len(payload["queries"]) == 3
    assert len(payload["query_plan"]) == 3
    assert payload["candidates"]
    assert any(item["source"] == "openalex" for item in payload["candidates"])
    assert all("relevance_score" in item for item in payload["candidates"])
