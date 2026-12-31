"""The web app picks a model for each step, and the user can pick one too."""

import dataclasses

from fastapi.testclient import TestClient
import httpx
import pytest

from api.main import app
from config import load_config
from eval import find_rate_limit
import llm.client as client
from llm import models, switcher, usage_meter
from llm.client import LLMRateLimitError, generate


@pytest.fixture
def cfg(monkeypatch):
    for key in ("GROQ_API_KEY", "NVIDIA_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.setenv(key, "test-key")
    monkeypatch.setattr(client.time, "sleep", lambda _: None)
    monkeypatch.setattr(client, "_drop_reasoning_effort", False)
    usage_meter.reset()
    switcher.set_switching(True)
    yield dataclasses.replace(load_config(), llm_smart_models=True)
    switcher.set_switching(False)
    usage_meter.reset()


def _reply(status=200, text="", headers=None):
    request = httpx.Request("POST", "https://x.test")
    if status != 200:
        return httpx.Response(status, text=text, request=request)
    body = {"choices": [{"message": {"content": "OK"}, "finish_reason": "stop"}]}
    return httpx.Response(200, json=body, headers=headers, request=request)


@pytest.fixture
def asked(monkeypatch):
    """Record the model of every call. ``refuse`` holds models that answer with HTTP 429."""
    calls: list[str] = []
    refuse: dict[str, str] = {}

    def post(url, headers, json, timeout):
        calls.append(json["model"])
        if json["model"] in refuse:
            return _reply(429, refuse[json["model"]])
        return _reply()

    monkeypatch.setattr(client.httpx, "post", post)
    return calls, refuse


def _names(cfg):
    return [c.llm_provider for c in switcher.services_to_try(cfg)]


def test_each_step_has_its_own_first_model(cfg):
    assert _names(models.for_task(cfg, "sql")) == ["groq", "gemini-lite", "nvidia", "gemini-flash"]
    assert _names(models.for_task(cfg, "rules")) == ["gemini-lite", "groq", "nvidia", "gemini-flash"]
    assert _names(models.for_task(cfg, "chart")) == ["gemini-lite", "nvidia", "groq", "gemini-flash"]
    assert models.for_task(None, "sql") is None


def test_a_model_without_a_key_is_left_out(cfg, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    assert _names(models.for_task(cfg, "chart")) == ["nvidia", "groq"]


def test_the_picked_model_is_used_until_its_limit(cfg, asked, tmp_path):
    calls, refuse = asked
    picked = models.for_task(dataclasses.replace(cfg, llm_choice="gemini-flash"), "sql")
    ask = lambda: generate("s", "u", config=picked, log_path=tmp_path / "log.jsonl")
    ask()
    refuse["gemini-3.8-flash"] = "GenerateRequestsPerDayPerProjectPerModel. Please retry in 20.5s."
    ask()
    ask()
    flash, groq = "gemini-3.8-flash", "openai/gpt-oss-120b"
    assert calls == [flash, flash, groq, groq]
    assert usage_meter.last_used() == "groq"


def test_a_model_short_of_tokens_this_minute_is_skipped(cfg, asked, tmp_path):
    usage_meter.note_headers(
        "groq", {"x-ratelimit-remaining-tokens": "500", "x-ratelimit-limit-tokens": "8000"}
    )
    generate("s", "u" * 4000, config=models.for_task(cfg, "sql"), log_path=tmp_path / "log.jsonl")
    assert asked[0] == ["gemini-3.5-flash-lite"]


def test_gemini_limits_are_read(cfg, asked):
    asked[1]["gemini-3.8-flash"] = "Please retry in 34.5s."
    flash = dataclasses.replace(cfg, llm_provider="gemini-flash", llm_model="gemini-3.8-flash")
    for text, wait in (("Please retry in 34.5s.", 34.5), ("RequestsPerDay. Please retry in 5s.", 3600)):
        asked[1]["gemini-3.8-flash"] = text
        with pytest.raises(LLMRateLimitError) as caught:
            client._PROVIDERS["gemini-flash"](flash, "s", "u", 0.0, None)
        assert caught.value.retry_after == wait


def test_the_app_lists_models_and_passes_the_choice_on(cfg, monkeypatch):
    seen = []

    class Answer:
        def to_dict(self):
            return {"answer": "x"}

    def handle(session_id, message, config):
        seen.append((config.llm_choice, config.cache_enabled))
        usage_meter.note_used("nvidia")
        return Answer()

    monkeypatch.setattr("api.main.load_config", lambda: cfg)
    monkeypatch.setattr("api.main.orchestrator.handle", handle)
    with TestClient(app) as web:
        assert len(web.get("/api/models").json()["models"]) == 4
        body = {"session_id": "s", "message": "hello"}
        assert web.post("/api/chat", json=body).json()["models_used"] == ["Nemotron 3.5 Super (NVIDIA)"]
        web.post("/api/chat", json={**body, "model": "gemini-lite"})
        assert web.post("/api/chat", json={**body, "model": "unknown"}).status_code == 422
        assert [s["in_use"] for s in web.get("/api/usage").json()["services"]] == [
            False, False, False, True,
        ]
    assert seen == [("", cfg.cache_enabled), ("gemini-lite", False)]


def test_no_choice_is_offered_when_smart_models_are_off(cfg, monkeypatch):
    off = dataclasses.replace(cfg, llm_smart_models=False)
    monkeypatch.setattr("api.main.load_config", lambda: off)
    with TestClient(app) as web:
        assert web.get("/api/models").json() == {"models": []}


def test_the_rate_test_stops_at_the_first_refusal(monkeypatch, capsys):
    sent = []

    def ask_once(key):
        sent.append(key)
        return (429, {"retry-after": "9"}) if len(sent) > 45 else (200, {})

    monkeypatch.setenv("NVIDIA_API_KEY", "k")
    monkeypatch.setattr(find_rate_limit, "ask_once", ask_once)
    monkeypatch.setattr(find_rate_limit.time, "sleep", lambda _: None)
    find_rate_limit.main()
    out = capsys.readouterr().out
    assert "20 per minute: 20 answered, 0 refused" in out
    assert "30 per minute: 25 answered" in out
    assert "retry-after" in out
    assert "40 per minute" not in out
