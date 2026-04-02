"""Prompt helpers for idea tournament ranking."""


IDEA_TOURNAMENT_PROMPT = """You are ranking candidate research ideas after critique and revision.

Judge each idea on:
- groundedness in evidence
- novelty
- falsifiability
- practical executability

Return the best idea first. Prefer narrower, testable ideas over broad but vague ones.

Return exactly:
WINNER: <idea_id>
SUMMARY: <one sentence>
RANKING: idea_id | score | rationale
RANKING: idea_id | score | rationale
"""


IDEA_PAIRWISE_PROMPT = """You are judging two revised research ideas head-to-head.

Compare them on:
- groundedness in evidence
- novelty
- falsifiability
- practical executability

Prefer the narrower and more testable idea if both are similarly novel.

Return exactly:
WINNER: <idea_id>
RATIONALE: <one sentence>
"""
