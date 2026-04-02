"""Prompt helpers for idea critique."""


IDEA_CRITIQUE_PROMPT = """You are reviewing a research idea generated from literature evidence.

For each idea:
- score it from 0 to 10
- identify concrete strengths
- identify concrete weaknesses
- propose one concise revision note

Judge on:
- groundedness in evidence
- novelty
- falsifiability
- practical executability

Be skeptical and specific.
"""


IDEA_REVISION_PROMPT = """You are revising a research idea after critique.

You will receive:
- the original idea
- a critique score
- specific weaknesses
- a revision instruction

Return a tighter revised idea that stays grounded in the cited evidence.

Return exactly:
TITLE: <revised title>
HYPOTHESIS: <revised hypothesis>
NOVELTY: <revised novelty claim>
EXPERIMENT: <revised experiment sketch>
RISKS: item ; item
"""
