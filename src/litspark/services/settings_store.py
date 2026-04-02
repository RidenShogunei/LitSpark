"""Persistent local settings for the LitSpark web workbench."""

from __future__ import annotations

import json
import os
from pathlib import Path


DEFAULT_SETTINGS_PATH = Path(".litspark") / "settings.json"


def resolve_settings_path(path: str | None = None) -> Path:
    target = Path(path) if path else DEFAULT_SETTINGS_PATH
    resolved = target.expanduser().resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    return resolved


def load_saved_settings(path: str | None = None) -> dict[str, str]:
    settings_path = resolve_settings_path(path)
    if not settings_path.exists():
        return {}
    try:
        data = json.loads(settings_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return {str(key): str(value) for key, value in data.items() if value is not None}


def save_settings(data: dict[str, str], path: str | None = None) -> Path:
    settings_path = resolve_settings_path(path)
    normalized = {str(key): str(value) for key, value in data.items() if value is not None}
    settings_path.write_text(json.dumps(normalized, ensure_ascii=False, indent=2), encoding="utf-8")
    return settings_path


def resolve_provider_settings() -> dict[str, str]:
    saved = load_saved_settings()
    return {
        "base_url": os.getenv("ANTHROPIC_BASE_URL") or saved.get("anthropic_base_url", ""),
        "api_key": os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN") or saved.get("anthropic_api_key", ""),
        "model": os.getenv("LITSPARK_ANTHROPIC_MODEL") or saved.get("anthropic_model", "claude-sonnet-4-5"),
    }


def provider_status() -> dict[str, str | bool]:
    resolved = resolve_provider_settings()
    env_override = any(
        os.getenv(name)
        for name in ("ANTHROPIC_BASE_URL", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "LITSPARK_ANTHROPIC_MODEL")
    )
    has_key = bool(resolved["api_key"])
    has_base_url = bool(resolved["base_url"])
    configured = has_key or has_base_url
    source = "environment" if env_override else ("saved settings" if configured else "heuristic fallback")
    return {
        "configured": configured,
        "source": source,
        "base_url": resolved["base_url"],
        "model": resolved["model"],
        "has_key": has_key,
    }
