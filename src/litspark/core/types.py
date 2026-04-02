"""Shared enums and simple typed constants."""

from typing import Literal

ProviderName = Literal["anthropic"]
SourceKind = Literal["text", "pdf", "doi", "arxiv"]
