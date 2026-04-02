"""Factory for LLM providers."""

from __future__ import annotations

from litspark.providers.base import LLMProvider
from litspark.services.settings_store import resolve_provider_settings


def get_default_provider() -> LLMProvider | None:
    settings = resolve_provider_settings()
    if not settings["api_key"] and not settings["base_url"]:
        return None
    from litspark.providers.anthropic_provider import AnthropicProvider

    return AnthropicProvider(model=settings["model"], api_key=settings["api_key"], base_url=settings["base_url"])
