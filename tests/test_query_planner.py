from litspark.services.query_planner import build_query_plan


def test_build_query_plan_fallback_generates_source_specific_steps(monkeypatch):
    monkeypatch.setattr("litspark.services.query_planner.get_default_provider", lambda: None)

    steps = build_query_plan("多模态 RAG 中的证据对齐与忠实性", rounds=3, source="all")

    assert len(steps) == 3
    assert all("query" in step for step in steps)
    assert any(step["source"] == "arxiv" for step in steps)
    assert any("evidence" in step["query"].lower() or "faithfulness" in step["query"].lower() for step in steps)


def test_build_query_plan_uses_llm_when_available(monkeypatch):
    class FakeProvider:
        def generate_text(self, prompt: str, *, system_prompt: str | None = None) -> str:
            return '{"steps":[{"source":"arxiv","purpose":"broad discovery","query":"multimodal rag faithfulness"},{"source":"crossref","purpose":"publication search","query":"multimodal rag evidence alignment"}]}'

    monkeypatch.setattr("litspark.services.query_planner.get_default_provider", lambda: FakeProvider())

    steps = build_query_plan("多模态 RAG 中的证据对齐与忠实性", rounds=3, source="all")

    assert len(steps) == 2
    assert steps[0]["source"] == "arxiv"
    assert steps[0]["query"] == "multimodal rag faithfulness"
