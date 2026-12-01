"""Google Gemini API, free tier. Default model Gemini 3.8 Flash. Reads images (photos, scans) and text."""
import base64
import json
import os

import time

import httpx

from .base import LLMRequest, NotAvailable, ProviderError, RateLimited


class GeminiProvider:
    name = "gemini"
    supports_images = True

    def __init__(self):
        self.key = os.getenv("GEMINI_API_KEY", "")
        self.model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
        # a second free model to try when the first is overloaded or out of quota
        self.fallback_model = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash")
        self.last_model = self.model
        self.base = os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta")

    def available(self) -> bool:
        return bool(self.key)

    def complete_json(self, req: LLMRequest) -> dict:
        err = None
        for model in dict.fromkeys([self.model, self.fallback_model]):
            try:
                self.last_model = model
                return self._call(req, model)
            except (RateLimited, ProviderError) as e:
                if "network error" in str(e) or "invalid JSON" in str(e) or "unexpected body" in str(e):
                    raise
                err = e
        raise err

    def _call(self, req: LLMRequest, model: str) -> dict:
        if not self.available():
            raise NotAvailable("GEMINI_API_KEY not set")
        parts = [{"text": req.user}]
        for im in req.images:
            parts.append({"inline_data": {"mime_type": im.mime, "data": base64.b64encode(im.data).decode()}})
        body = {
            "systemInstruction": {"parts": [{"text": req.system}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"temperature": req.temperature, "responseMimeType": "application/json"},
        }
        url = f"{self.base}/models/{model}:generateContent"
        for attempt in range(4):  # transient 5xx ("high demand"): back off and retry
            try:
                r = httpx.post(url, json=body, headers={"x-goog-api-key": self.key}, timeout=90)
            except httpx.HTTPError as e:
                raise ProviderError(f"gemini network error: {e}") from e
            if r.status_code < 500 or attempt == 3:
                break
            time.sleep(2 * 2 ** attempt)
        if r.status_code == 429:
            raise RateLimited(r.text[:200])
        if r.status_code >= 400:
            raise ProviderError(f"gemini {r.status_code}: {r.text[:200]}")
        try:
            text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text)
        except (KeyError, IndexError, json.JSONDecodeError) as e:
            raise ProviderError(f"gemini returned an unexpected body: {r.text[:200]}") from e
