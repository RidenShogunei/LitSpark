"""Automated multi-round collection and reranking for research topics."""

from __future__ import annotations

import re

from litspark.services.query_planner import build_query_plan
from litspark.services.discovery import search_paper_candidates
from litspark.services.openalex_expand import expand_paper_network


STOPWORDS = {
    "a",
    "an",
    "and",
    "the",
    "for",
    "of",
    "to",
    "in",
    "on",
    "with",
    "using",
    "from",
    "by",
    "study",
    "paper",
}


def _tokenize(text: str) -> set[str]:
    return {part for part in re.findall(r"[a-z0-9]+", text.lower()) if len(part) > 2 and part not in STOPWORDS}


def _score_candidate(topic: str, item: dict[str, object]) -> tuple[float, str]:
    topic_tokens = _tokenize(topic)
    title_tokens = _tokenize(str(item.get("title") or ""))
    summary_tokens = _tokenize(str(item.get("summary") or ""))
    combined = title_tokens | summary_tokens
    if not topic_tokens:
        return 0.0, "No topic tokens available."

    overlap = topic_tokens & combined
    title_overlap = topic_tokens & title_tokens
    coverage = len(overlap) / max(1, len(topic_tokens))
    title_bonus = len(title_overlap) / max(1, len(topic_tokens))
    venue_bonus = 0.08 if item.get("source") == "arxiv" else 0.05
    relation_bonus = 0.06 if item.get("metadata", {}).get("relation") in {"reference", "related"} else 0.0
    score = min(1.0, coverage * 0.75 + title_bonus * 0.15 + venue_bonus + relation_bonus)
    if overlap:
        why = f"Matched topic tokens: {', '.join(sorted(list(overlap))[:5])}"
    else:
        why = "Low lexical overlap with the topic."
    return score, why


def _dedupe(items: list[dict[str, object]]) -> list[dict[str, object]]:
    seen: set[str] = set()
    deduped: list[dict[str, object]] = []
    for item in items:
        key = "|".join(
            [
                str(item.get("import_kind") or ""),
                str(item.get("import_value") or ""),
                str(item.get("title") or "").strip().lower(),
            ]
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)
    return deduped


def collect_topic_candidates(
    topic: str,
    *,
    rounds: int = 3,
    source: str = "all",
    per_round: int = 6,
    min_score: float = 0.2,
    include_expansion: bool = True,
) -> dict[str, object]:
    query_plan = build_query_plan(topic, rounds=rounds, source=source)
    collected: list[dict[str, object]] = []

    for round_index, step in enumerate(query_plan, start=1):
        query = str(step.get("query", "")).strip()
        step_source = str(step.get("source", source or "all")).strip().lower() or "all"
        purpose = str(step.get("purpose", "search")).strip()
        items = search_paper_candidates(query, max_results=per_round, source=step_source)
        for item in items:
            score, why = _score_candidate(topic, item)
            enriched = dict(item)
            enriched["search_round"] = round_index
            enriched["query"] = query
            enriched["query_source"] = step_source
            enriched["query_purpose"] = purpose
            enriched["relevance_score"] = round(score, 3)
            enriched["why_found"] = why
            collected.append(enriched)

    ranked = sorted(_dedupe(collected), key=lambda item: float(item.get("relevance_score") or 0.0), reverse=True)

    if include_expansion and ranked:
        seed_candidates = [item for item in ranked[:2] if item.get("doi") or item.get("title")]
        expanded: list[dict[str, object]] = []
        for seed in seed_candidates:
            network = expand_paper_network(
                doi=str(seed.get("doi") or "") or None,
                title=str(seed.get("title") or "") or None,
                max_results=4,
            )
            for relation in ("references", "related"):
                for item in network.get(relation, []):
                    score, why = _score_candidate(topic, item)
                    enriched = dict(item)
                    enriched["search_round"] = rounds + 1
                    enriched["query"] = f"{topic} expansion"
                    enriched["query_source"] = "openalex"
                    enriched["query_purpose"] = relation
                    enriched["relevance_score"] = round(score, 3)
                    enriched["why_found"] = why if score >= min_score else f"{why} Expanded from {seed.get('title', 'seed')}."
                    expanded.append(enriched)
        ranked = sorted(_dedupe(ranked + expanded), key=lambda item: float(item.get("relevance_score") or 0.0), reverse=True)

    filtered = [item for item in ranked if float(item.get("relevance_score") or 0.0) >= min_score]
    return {
        "topic": topic,
        "queries": [step["query"] for step in query_plan],
        "query_plan": query_plan,
        "rounds": rounds,
        "source": source,
        "include_expansion": include_expansion,
        "candidates": filtered[: max(per_round, 8)],
    }
