"""Prompt helpers for evidence extraction."""


EVIDENCE_EXTRACTION_PROMPT = """You are extracting structured evidence from a research paper.

Return concise evidence items that are directly supported by the paper text.
Prefer items that describe:
- core claim
- proposed method
- empirical result
- limitation
- open question

Never invent claims beyond the source text.
"""
