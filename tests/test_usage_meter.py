"""The app shows how many AI calls and tokens are left."""

import dataclasses

from fastapi.testclient import TestClient
import httpx
import pytest

import api.main as main
from config import load_config
import llm.client as client
from llm import switcher, usage_meter
from llm.client import generate

LIMITS = {
    "x-ratelimit-remaining-requests": "84",
    "x-ratelimit-limit-requests": "100",
    "x-ratelimit-remaining-tokens": "7200",
    "x-ratelimit-limit-tokens": "8000",
}


@pytest.fixture(autouse=True)
def clean():
    usage_meter.reset()
    main.reset_rate_limits()
    yield
    usage_meter.reset()
    main.reset_rate_limits()


@pytest.fixture
def cfg(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk-test")
    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-test")
    config = dataclasses.replace(
        load_config(),
        llm_provider="groq",
        llm_model="openai/gpt-oss-120b",
        llm_backup_provider="nvidia",
        llm_smart_models=False,
        llm_backup_model="nvidia/nemotron-3.5-super-vl-120b-a12b",
        llm_switch_reserve=5,
    )
    monkeypatch.setattr(main, "load_config", lambda: config)
    return config


def _reply(headers: dict[str, str]) -> httpx.Response:
    body = {
        "choices": [{"message": {"content": "OK"}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 900, "completion_tokens": 100, "total_tokens": 1000},
    }
    return httpx.Response(200, json=body, headers=headers, request=httpx.Request("POST", "https://x.test"))


def test_usage_shows_what_is_left_and_what_was_used(cfg, monkeypatch, tmp_path):
    monkeypatch.setattr(client.httpx, "post", lambda *a, **k: _reply(LIMITS))
    with TestClient(main.app) as web:
        generate("sys", "user", config=cfg, log_path=tmp_path / "log.jsonl")
        groq, nvidia = web.get("/api/usage").json()["services"]
    assert groq == {
        "name": "groq",
        "in_use": True,
        "calls_left": 84,
        "calls_limit": 100,
        "tokens_left": 7200,
        "tokens_limit": 8000,
        "calls_made": 1,
        "tokens_used": 1000,
    }
    assert nvidia["name"] == "nvidia"
    assert nvidia["in_use"] is False
    assert nvidia["calls_left"] is None
    assert nvidia["calls_made"] == 0


def test_usage_shows_the_backup_in_use_after_a_switch(cfg, monkeypatch, tmp_path):
    nearly_empty = {**LIMITS, "x-ratelimit-remaining-requests": "5"}
    monkeypatch.setattr(client.httpx, "post", lambda *a, **k: _reply(nearly_empty))
    with TestClient(main.app) as web:
        generate("sys", "user", config=cfg, log_path=tmp_path / "log.jsonl")
        services = web.get("/api/usage").json()["services"]
    assert [(s["name"], s["in_use"]) for s in services] == [("groq", False), ("nvidia", True)]


def test_tokens_per_minute_are_full_again_after_a_minute(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(usage_meter.time, "monotonic", lambda: now[0])
    usage_meter.note_headers("groq", LIMITS)
    assert usage_meter.summary("groq")["tokens_left"] == 7200
    now[0] += 60
    assert usage_meter.summary("groq")["tokens_left"] == 8000
    assert usage_meter.summary("groq")["calls_left"] == 84


def test_unreadable_headers_are_ignored():
    usage_meter.note_headers("groq", {"x-ratelimit-remaining-requests": "many"})
    usage_meter.note_headers("nvidia", None)
    assert usage_meter.summary("groq")["calls_left"] is None


def test_checking_usage_does_not_use_up_the_30_questions_per_minute(cfg):
    with TestClient(main.app) as web:
        codes = {web.get("/api/usage").status_code for _ in range(40)}
        assert codes == {200}
        assert web.get("/api/health").status_code == 200
