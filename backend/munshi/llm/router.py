"""Routes each request to a model and falls back on rate limits. Every call is logged with the model used.

    vision tasks: Gemini -> (local OCR -> Groq)
    text tasks:   Groq   -> Gemini

Modes (MUNSHI_LLM_MODE):
    live    call providers; reuse and write recordings (default when an API key is set)
    replay  recordings only; a miss raises NotAvailable (default with no keys: CI, judges)
    off     never call a model; agents use their deterministic fallbacks
"""
from __future__ import annotations

import os
import time

from . import ocr
from .base import CallRecord, LLMRequest, LLMResult, NotAvailable, ProviderError, RateLimited
from .gemini import GeminiProvider
from .groq import GroqProvider
from ..paths import load_env
from .recorded import Recordings

load_env()


class Router:
    def __init__(self, mode: str | None = None, providers: dict | None = None, recordings: Recordings | None = None):
        self.providers = providers or {"gemini": GeminiProvider(), "groq": GroqProvider()}
        any_key = any(p.available() for p in self.providers.values())
        self.mode = mode or os.getenv("MUNSHI_LLM_MODE") or ("live" if any_key else "replay")
        self.recordings = recordings or Recordings()
        self.log: list[CallRecord] = []

    def _chain(self, req: LLMRequest):
        if req.images:
            return [("gemini", False), ("groq", True)]  # (provider, via OCR)
        return [("groq", False), ("gemini", False)]

    def complete(self, req: LLMRequest) -> LLMResult:
        if self.mode == "off":
            self._record(req, "none", "none", False, 0, False, None, "llm mode off")
            raise NotAvailable("LLM mode is off")
        hit = self.recordings.get(req)
        if hit is not None:
            self._record(req, hit["provider"], hit["model"], True, 0, True, None, None)
            return LLMResult(hit["data"], hit["provider"], hit["model"], 0, cached=True)
        if self.mode == "replay":
            self._record(req, "none", "none", False, 0, False, None, "no recording")
            raise NotAvailable(f"no recorded response for {req.task}")
        first, last_err = None, None
        for name, via_ocr in self._chain(req):
            prov = self.providers.get(name)
            if prov is None or not prov.available():
                continue
            sub = req
            if via_ocr:
                if not ocr.available():
                    continue
                text = "\n\n".join(ocr.image_to_text(im.data) for im in req.images)
                sub = LLMRequest(req.task, req.system, req.user + "\n\nOCR text of the document:\n" + text,
                                 [], req.json_schema, req.temperature)
            t0 = time.time()
            try:
                data = prov.complete_json(sub)
            except RateLimited as e:
                last_err = e
                self._record(req, name, prov.model, False, int((time.time() - t0) * 1000), False, first, f"rate limited: {e}")
                first = first or name
                continue
            except ProviderError as e:
                last_err = e
                self._record(req, name, prov.model, False, int((time.time() - t0) * 1000), False, first, str(e))
                first = first or name
                continue
            ms = int((time.time() - t0) * 1000)
            model = getattr(prov, "last_model", prov.model) + (" (via local OCR)" if via_ocr else "")
            self._record(req, name, model, True, ms, False, first, None)
            self.recordings.put(req, name, model, data)
            return LLMResult(data, name, model, ms, fallback_from=first)
        raise NotAvailable(f"no provider could serve {req.task}: {last_err}")

    def _record(self, req, provider, model, ok, ms, cached, fallback_from, error):
        self.log.append(CallRecord(req.task, provider, model, ok, ms, cached, fallback_from, error))


_router: Router | None = None


def get_router() -> Router:
    global _router
    if _router is None:
        _router = Router()
    return _router
