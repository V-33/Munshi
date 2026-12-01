"""Groq (OpenAI-compatible API), free plan. gpt-oss-120b for text; a vision model (Qwen) as a backup photo reader."""
import base64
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
        # second free model, used when the first hits its per-minute or per-day limit
        self.fallback_model = os.getenv("GROQ_FALLBACK_MODEL", "qwen/qwen3.8-27b")
        self.last_model = self.model
        self.url = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1") + "/chat/completions"

    def available(self) -> bool:
        return bool(self.key)

    def complete_json(self, req: LLMRequest) -> dict:
        err = None
        for model in dict.fromkeys([self.model, self.fallback_model]):
            try:
                self.last_model = model
                return self._call(req, model)
            except RateLimited as e:
                err = e
        raise err

    def _call(self, req: LLMRequest, model: str) -> dict:
        if not self.available():
            raise NotAvailable("GROQ_API_KEY not set")
        if req.images and not self.supports_images:
            raise ProviderError("this Groq model is text-only")
        user = req.user
        if req.images:
            user = [{"type": "text", "text": req.user}] + [
                {"type": "image_url", "image_url": {"url": f"data:{im.mime};base64,{base64.b64encode(im.data).decode()}"}}
                for im in req.images]
        body = {
            "model": model,
            "temperature": req.temperature,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": req.system}, {"role": "user", "content": user}],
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


class GroqVisionProvider(GroqProvider):
    """Backup photo reader on Groq's free plan, used when Gemini is busy or out of quota."""

    name = "groq_vision"
    supports_images = True

    def __init__(self):
        super().__init__()
        self.model = os.getenv("GROQ_VISION_MODEL", "qwen/qwen3.8-27b")
        self.fallback_model = self.model
