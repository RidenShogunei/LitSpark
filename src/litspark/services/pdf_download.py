"""Download PDF assets into the local LitSpark cache."""

from __future__ import annotations

import re
from pathlib import Path

import httpx


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", value).strip("-").lower()
    return cleaned or "paper"


def download_pdf_to_cache(url: str, *, title_hint: str = "paper", cache_dir: str | None = None, timeout: float = 30.0) -> Path:
    base_dir = Path(cache_dir or ".litspark/downloads").expanduser().resolve()
    base_dir.mkdir(parents=True, exist_ok=True)
    target = base_dir / f"{_slugify(title_hint)[:80]}.pdf"

    with httpx.Client(timeout=timeout, follow_redirects=True, headers={"User-Agent": "LitSpark/0.1.0"}) as client:
        response = client.get(url)
        response.raise_for_status()
        content_type = str(response.headers.get("content-type", "")).lower()
        if "pdf" not in content_type and not url.lower().endswith(".pdf"):
            raise ValueError(f"URL did not return a PDF: {url}")
        target.write_bytes(response.content)
    return target
