"""Query planning for paper collection."""

from __future__ import annotations

import json
import re

from litspark.services.provider_factory import get_default_provider


PLANNER_SYSTEM_PROMPT = """You plan literature-search queries for research agents.
Return strict JSON only. No markdown.
Schema:
{"steps":[{"source":"arxiv|crossref","purpose":"short label","query":"search string"}]}
Rules:
- Produce concise search queries.
- Prefer English search strings for arXiv.
- Crossref queries can be slightly broader and more publication-like.
- If the topic is Chinese, translate it into natural English research terms.
- Keep at most 6 steps.
"""

CHINESE_GLOSSARY = {
    "多模态": "multimodal",
    "rag": "retrieval augmented generation",
    "检索增强生成": "retrieval augmented generation",
    "证据对齐": "evidence alignment",
    "忠实性": "faithfulness",
    "事实性": "factuality",
    "检索": "retrieval",
    "生成": "generation",
    "幻觉": "hallucination",
    "推理": "reasoning",
    "文献": "literature",
    "综述": "survey",
    "智能体": "agent",
    "代理": "agent",
    "评测": "benchmark",
    "基准": "benchmark",
    "可靠性": "reliability",
    "对齐": "alignment",
    "grounding": "grounding",
    "证据": "evidence",
    "问答": "question answering",
}


def _contains_cjk(text: str) -> bool:
    return any("\u4e00" <= char <= "\u9fff" for char in text)


def _english_hint(topic: str) -> str:
    lowered = topic.lower()
    replacements: list[str] = []
    for key, value in CHINESE_GLOSSARY.items():
        if key in lowered:
            replacements.append(value)
    deduped = []
    for item in replacements:
        if item not in deduped:
            deduped.append(item)
    if deduped:
        return " ".join(deduped)
    ascii_terms = re.findall(r"[a-zA-Z][a-zA-Z0-9\-+/]*", topic)
    return " ".join(ascii_terms[:8]).strip()


def _fallback_query_plan(topic: str, rounds: int, source: str) -> list[dict[str, str]]:
    english = _english_hint(topic) or topic
    base = english if _contains_cjk(topic) else topic.strip()
    arxiv_base = english or base
    crossref_base = english or base
    templates = [
        ("arxiv", "broad discovery", arxiv_base),
        ("crossref", "review or survey", f"{crossref_base} survey"),
        ("arxiv", "benchmark and evaluation", f"{arxiv_base} benchmark"),
        ("crossref", "failure analysis", f"{crossref_base} faithfulness reliability"),
        ("arxiv", "method-focused", f"{arxiv_base} retrieval grounding"),
        ("crossref", "publication-style query", f"{crossref_base} evidence alignment"),
    ]
    steps: list[dict[str, str]] = []
    allowed = {"all", "arxiv", "crossref"}
    clean_source = source if source in allowed else "all"
    for step_source, purpose, query in templates:
        if clean_source != "all" and step_source != clean_source:
            continue
        if not query.strip():
            continue
        steps.append({"source": step_source, "purpose": purpose, "query": query.strip()})
        if len(steps) >= max(1, rounds):
            break
    return steps


def _llm_query_plan(topic: str, rounds: int, source: str) -> list[dict[str, str]]:
    provider = get_default_provider()
    if provider is None:
        return []
    prompt = (
        f"Topic: {topic}\n"
        f"Preferred source: {source}\n"
        f"Need {rounds} search steps.\n"
        "Plan source-specific literature-search queries."
    )
    try:
        text = provider.generate_text(prompt, system_prompt=PLANNER_SYSTEM_PROMPT)
        payload = json.loads(text)
        steps = payload.get("steps", [])
        normalized: list[dict[str, str]] = []
        for item in steps[:6]:
            step_source = str(item.get("source", "crossref")).strip().lower()
            purpose = str(item.get("purpose", "search")).strip()
            query = str(item.get("query", "")).strip()
            if step_source not in {"arxiv", "crossref"} or not query:
                continue
            normalized.append({"source": step_source, "purpose": purpose or "search", "query": query})
        return normalized[: max(1, rounds)]
    except Exception:
        return []


def build_query_plan(topic: str, rounds: int = 3, source: str = "all") -> list[dict[str, str]]:
    llm_steps = _llm_query_plan(topic, rounds=rounds, source=source)
    if llm_steps:
        return llm_steps
    return _fallback_query_plan(topic, rounds=rounds, source=source)
