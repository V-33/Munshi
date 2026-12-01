"""Recorded responses, keyed by a hash of the request. Lets CI and judges run without API keys."""
import hashlib
import json
from pathlib import Path

from ..paths import RECORDINGS
from .base import LLMRequest


def request_key(req: LLMRequest) -> str:
    h = hashlib.sha256()
    for part in (req.task, req.system, req.user):
        h.update(part.encode())
        h.update(b"\x00")
    for im in req.images:
        h.update(hashlib.sha256(im.data).digest())
    return h.hexdigest()[:32]


class Recordings:
    def __init__(self, root: Path = RECORDINGS):
        self.root = root

    def path(self, req: LLMRequest) -> Path:
        return self.root / req.task / f"{request_key(req)}.json"

    def get(self, req: LLMRequest):
        p = self.path(req)
        if p.exists():
            return json.loads(p.read_text())
        return None

    def put(self, req: LLMRequest, provider: str, model: str, data: dict):
        p = self.path(req)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"task": req.task, "provider": provider, "model": model, "data": data}, indent=2))
