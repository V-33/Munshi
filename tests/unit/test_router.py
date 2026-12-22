"""The model router: vision and text routing, fallback on rate limits, logging, recordings."""
import pytest

from munshi.llm.base import Image, LLMRequest, NotAvailable, RateLimited
from munshi.llm.recorded import Recordings
from munshi.llm.router import Router


class Fake:
    def __init__(self, name, images, fail=None):
        self.name, self.model, self.supports_images, self.fail, self.calls = name, f"{name}-model", images, fail, 0

    def available(self):
        return True

    def complete_json(self, req):
        self.calls += 1
        if self.fail:
            raise self.fail("slow down")
        return {"served_by": self.name}


def make(tmp_path, **fails):
    provs = {"gemini": Fake("gemini", True, fails.get("gemini")), "groq": Fake("groq", False, fails.get("groq"))}
    return Router("live", provs, Recordings(tmp_path)), provs


def test_text_goes_to_groq_and_images_to_gemini(tmp_path):
    r, _ = make(tmp_path)
    assert r.complete(LLMRequest("t", "s", "u")).provider == "groq"
    assert r.complete(LLMRequest("v", "s", "u", [Image(b"x")])).provider == "gemini"
    assert [c.provider for c in r.log] == ["groq", "gemini"]


def test_text_falls_back_to_gemini_on_rate_limit(tmp_path):
    r, _ = make(tmp_path, groq=RateLimited)
    res = r.complete(LLMRequest("t", "s", "u"))
    assert res.provider == "gemini" and res.fallback_from == "groq"
    assert [(c.provider, c.ok) for c in r.log] == [("groq", False), ("gemini", True)]


def test_recorded_response_replays_without_a_call(tmp_path):
    r, provs = make(tmp_path)
    r.complete(LLMRequest("t", "s", "u"))
    replay = Router("replay", {}, Recordings(tmp_path))
    res = replay.complete(LLMRequest("t", "s", "u"))
    assert res.cached and res.provider == "groq" and provs["groq"].calls == 1
    with pytest.raises(NotAvailable):
        replay.complete(LLMRequest("t", "s", "different"))


def test_off_mode_never_calls(tmp_path):
    r = Router("off", {}, Recordings(tmp_path))
    with pytest.raises(NotAvailable):
        r.complete(LLMRequest("t", "s", "u"))


def test_photo_falls_back_to_groq_vision_when_gemini_is_busy(tmp_path):
    provs = {"gemini": Fake("gemini", True, RateLimited), "groq_vision": Fake("groq_vision", True), "groq": Fake("groq", False)}
    r = Router("live", provs, Recordings(tmp_path))
    res = r.complete(LLMRequest("v", "s", "u", [Image(b"x")]))
    assert res.provider == "groq_vision" and res.fallback_from == "gemini"


def test_busy_provider_is_skipped_for_a_while(tmp_path):
    provs = {"gemini": Fake("gemini", True, RateLimited), "groq_vision": Fake("groq_vision", True), "groq": Fake("groq", False)}
    r = Router("live", provs, Recordings(tmp_path))
    r.complete(LLMRequest("v", "s", "first", [Image(b"x")]))
    res = r.complete(LLMRequest("v", "s", "second", [Image(b"y")]))
    assert res.provider == "groq_vision" and provs["gemini"].calls == 1  # not asked again while cooling down
    r.cool_until["gemini"] = 0
    r.complete(LLMRequest("v", "s", "third", [Image(b"z")]))
    assert provs["gemini"].calls == 2  # tried again once the cooldown is over


def test_recordings_can_be_read_only(tmp_path):
    """The web API reads committed recordings but never writes a visitor's model answers to disk."""
    provs = {"gemini": Fake("gemini", True), "groq": Fake("groq", False)}
    r = Router("live", provs, Recordings(tmp_path, save=False))
    r.complete(LLMRequest("t", "s", "u"))
    assert not any(tmp_path.rglob("*.json"))


def test_a_second_read_skips_the_first_reader(tmp_path):
    r, provs = make(tmp_path)
    provs["groq_vision"] = Fake("groq_vision", True)
    res = r.complete(LLMRequest("confirm", "s", "u", [Image(b"x")], exclude=("gemini",)))
    assert res.provider == "groq_vision" and provs["gemini"].calls == 0
