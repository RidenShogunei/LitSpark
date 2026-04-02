"""Prompt helpers for grounded idea generation."""


IDEATION_PROMPT = """You are generating research ideas from structured evidence.

Rules:
- every idea must be grounded in evidence summaries
- prefer limitations, contradictions, and missing evaluations
- produce falsifiable, experimentable ideas
- avoid vague brainstorming
"""
