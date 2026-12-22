"""Provider interface. Agents ask for a *task kind* ("vision" or "text"); the router picks the model."""
from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from typing import Protocol


class ProviderError(Exception):
    pass


class RateLimited(ProviderError):
    pass


class NotAvailable(ProviderError):
    """No key configured, offline mode, or no recorded response."""


@dataclass
class Image:
    data: bytes
    mime: str = "image/jpeg"


@dataclass
class LLMRequest:
    task: str  # e.g. "extract_invoice", "categorise_bank_txn", "owner_note"
    system: str
    user: str
    images: list[Image] = field(default_factory=list)
    json_schema: dict | None = None
    temperature: float = 0.0
    exclude: tuple = ()  # providers not to use, e.g. the one whose read this request double-checks


@dataclass
class LLMResult:
    data: dict
    provider: str
    model: str
    latency_ms: int
    cached: bool = False
    fallback_from: str | None = None


class Provider(Protocol):
    name: str
    model: str
    supports_images: bool

    def available(self) -> bool: ...

    def complete_json(self, req: LLMRequest) -> dict: ...


@dataclass
class CallRecord:
    task: str
    provider: str
    model: str
    ok: bool
    latency_ms: int
    cached: bool
    fallback_from: str | None
    error: str | None
    at: float = field(default_factory=time.time)

    def to_dict(self):
        return asdict(self)
