"""Groq (OpenAI-compatible API), free plan. Default model gpt-oss-120b. Text only."""
import json
import os

import time

import httpx

from .base import LLMRequest, NotAvailable, ProviderError, RateLimited


class GroqProvider:
    name = "groq"
    supports_images = False

    def __init__(self):
        self.key = os.getenv("GROQ_API_KEY", "")
        self.model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
        self.url = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1") + "/chat/completions"

    def available(self) -> bool:
        return bool(self.key)

    def complete_json(self, req: LLMRequest) -> dict:
        if not self.available():
            raise NotAvailable("GROQ_API_KEY not set")
        if req.images:
            raise ProviderError("groq provider is text-only")
        body = {
            "model": self.model,
            "temperature": req.temperature,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": req.system}, {"role": "user", "content": req.user}],
        }
        for attempt in range(4):  # transient 5xx ("high demand"): back off and retry
            try:
                r = httpx.post(self.url, json=body, headers={"Authorization": f"Bearer {self.key}"}, timeout=60)
            except httpx.HTTPError as e:
                raise ProviderError(f"groq network error: {e}") from e
            if r.status_code < 500 or attempt == 3:
                break
            time.sleep(2 * 2 ** attempt)
        if r.status_code == 429:
            raise RateLimited(r.text[:200])
        if r.status_code >= 400:
            raise ProviderError(f"groq {r.status_code}: {r.text[:200]}")
        content = r.json()["choices"][0]["message"]["content"]
        try:
            return json.loads(content)
        except json.JSONDecodeError as e:
            raise ProviderError(f"groq returned invalid JSON: {content[:200]}") from e
