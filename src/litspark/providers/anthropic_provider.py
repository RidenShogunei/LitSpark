"""Anthropic provider implementation."""

from __future__ import annotations

import os

from litspark.providers.base import LLMProvider
from litspark.services.settings_store import resolve_provider_settings


class AnthropicProvider(LLMProvider):
    def __init__(self, model: str | None = None, *, api_key: str | None = None, base_url: str | None = None) -> None:
        from anthropic import Anthropic

        resolved = resolve_provider_settings()
        client_kwargs = {}
        resolved_base_url = base_url or resolved["base_url"] or os.getenv("ANTHROPIC_BASE_URL")
        resolved_api_key = api_key or resolved["api_key"] or os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN")
        if resolved_base_url:
            client_kwargs["base_url"] = resolved_base_url
        if resolved_api_key:
            client_kwargs["api_key"] = resolved_api_key
        self._client = Anthropic(**client_kwargs)
        self._model = model or resolved["model"] or os.getenv("LITSPARK_ANTHROPIC_MODEL", "claude-sonnet-4-5")

    def generate_text(self, prompt: str, *, system_prompt: str | None = None) -> str:
        response = self._client.messages.create(
            model=self._model,
            system=system_prompt or "You are a precise research assistant.",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1200,
        )
        parts: list[str] = []
        for block in response.content:
            text = getattr(block, "text", None)
            if text:
                parts.append(text)
        return "\n".join(parts).strip()
