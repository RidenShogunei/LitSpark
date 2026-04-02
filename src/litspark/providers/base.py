"""Provider abstraction.

This project intentionally keeps the provider interface narrow so later support
for OpenAI, Gemini, or local models does not leak into workflow code.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class LLMProvider(ABC):
    @abstractmethod
    def generate_text(self, prompt: str, *, system_prompt: str | None = None) -> str:
        """Generate text for a prompt."""
