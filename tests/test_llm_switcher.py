"""The web app moves to the backup AI service before the main one runs out."""

import dataclasses
import json

from fastapi.testclient import TestClient
import httpx
import pytest

from api.main import app
from config import load_config
import llm.client as client
from llm import switcher
from llm.client import LLMRateLimitError, generate

GROQ = "openai/gpt-oss-120b"
NEMOTRON = "nvidia/nemotron-3.5-super-vl-120b-a12b"


def _ok(left: int | None = None) -> httpx.Response:
    headers = {} if left is None else {"x-ratelimit-remaining-requests": str(left)}
    body = {"choices": [{"message": {"content": "OK"}, "finish_reason": "stop"}]}
    return httpx.Response(200, json=body, headers=headers, request=httpx.Request("POST", "https://x.test"))


def _error(status: int, text: str = "") -> httpx.Response:
    return httpx.Response(status, text=text, request=httpx.Request("POST", "https://x.test"))


class Services:
    """Fake Groq and NVIDIA: gives prepared replies and records which service was asked."""

    def __init__(self) -> None:
        self.replies: dict[str, list] = {"groq": [], "nvidia": []}
        self.asked: list[str] = []
        self.sent: list[dict] = []
        self.timeouts: list[float] = []
        self.waits: list[float] = []
        self.now = 1000.0

    def post(self, url, headers, json, timeout):
        name = "groq" if "groq" in url else "nvidia"
        self.asked.append(name)
        self.sent.append(json)
        self.timeouts.append(timeout)
        reply = self.replies[name].pop(0) if self.replies[name] else _ok()
        if isinstance(reply, Exception):
            raise reply
        return reply


@pytest.fixture
def fake(monkeypatch, tmp_path):
    monkeypatch.setenv("GROQ_API_KEY", "gsk-test")
    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-test")
    services = Services()
    monkeypatch.setattr(client.httpx, "post", services.post)
    monkeypatch.setattr(client, "_drop_reasoning_effort", False)
    monkeypatch.setattr(client.time, "sleep", services.waits.append)
    monkeypatch.setattr(switcher.time, "monotonic", lambda: services.now)
    cfg = dataclasses.replace(
        load_config(),
        llm_provider="groq",
        llm_model=GROQ,
        llm_reasoning_effort="low",
        llm_backup_provider="nvidia",
        llm_smart_models=False,
        llm_backup_model=NEMOTRON,
        llm_backup_reasoning_effort="none",
        llm_switch_reserve=5,
    )
    services.log = tmp_path / "log.jsonl"
    services.ask = lambda: generate("sys", "user", config=cfg, log_path=services.log)
    switcher.set_switching(True)
    yield services
    switcher.set_switching(False)


def test_switches_before_the_limit_and_comes_back(fake):
    fake.replies["groq"] = [_ok(left=6), _ok(left=5)]
    assert [fake.ask() for _ in range(4)] == ["OK"] * 4
    assert fake.asked == ["groq", "groq", "nvidia", "nvidia"]
    assert fake.sent[2]["model"] == NEMOTRON
    assert fake.sent[2]["reasoning_effort"] == "none"
    logged = [json.loads(line)["provider"] for line in fake.log.read_text().splitlines()]
    assert logged == ["groq", "groq", "nvidia", "nvidia"]
    fake.now += switcher.LONG_REST_SECONDS + 1
    fake.ask()
    assert fake.asked[-1] == "groq"


@pytest.mark.parametrize(
    ("problem", "rest_seconds"),
    [
        (_error(429, "Please try again in 20s"), switcher.SHORT_REST_SECONDS),
        (_error(429, "Please try again in 14m24s"), switcher.LONG_REST_SECONDS),
        (_error(401, "bad key"), switcher.LONG_REST_SECONDS),
        (_error(503), switcher.SHORT_REST_SECONDS),
        (httpx.ReadTimeout("slow"), switcher.SLOW_REST_SECONDS),
    ],
)
def test_an_error_is_hidden_by_the_backup(fake, problem, rest_seconds):
    fake.replies["groq"] = [problem]
    assert fake.ask() == "OK"
    assert fake.asked == ["groq", "nvidia"]
    assert fake.waits == []
    assert client.was_daily_limit_reached() is False
    fake.now += rest_seconds - 1
    fake.ask()
    assert fake.asked[-1] == "nvidia"
    fake.now += 2
    fake.ask()
    assert fake.asked[-1] == "groq"


def test_the_reserve_is_used_when_the_backup_fails(fake):
    fake.replies["groq"] = [_ok(left=5), _ok(left=4)]
    fake.replies["nvidia"] = [_error(503)]
    fake.ask()
    assert fake.ask() == "OK"
    assert fake.asked == ["groq", "nvidia", "groq"]


def test_a_stuck_backup_is_not_asked_again_at_once(fake):
    fake.replies["groq"] = [_ok(left=99), _ok(left=98), _ok(left=97)]
    fake.replies["nvidia"] = [httpx.ReadTimeout("slow")]
    switcher.rest("groq", switcher.LONG_REST_SECONDS, "test", on_reserve=True)
    assert [fake.ask() for _ in range(3)] == ["OK"] * 3
    assert fake.asked == ["nvidia", "groq", "groq", "groq"]
    assert set(fake.timeouts) == {switcher.SWITCH_TIMEOUT_SECONDS}


def test_two_stuck_services_give_an_error_without_retries(fake):
    fake.replies["groq"] = [httpx.ReadTimeout("slow")]
    fake.replies["nvidia"] = [httpx.ReadTimeout("slow")]
    with pytest.raises(httpx.ReadTimeout):
        fake.ask()
    assert fake.asked == ["groq", "nvidia"]


def test_an_error_is_shown_only_when_both_services_fail(fake):
    fake.replies["groq"] = [_error(429, "Please try again in 14m24s")]
    fake.replies["nvidia"] = [_error(429, "Too Many Requests") for _ in range(4)]
    with pytest.raises(LLMRateLimitError, match="NVIDIA"):
        fake.ask()


def test_test_runs_never_switch(fake):
    switcher.set_switching(False)
    fake.replies["groq"] = [_ok(left=1), _error(429, "Please try again in 14m24s")]
    fake.ask()
    with pytest.raises(LLMRateLimitError, match="Groq"):
        fake.ask()
    assert fake.asked == ["groq", "groq"]


def test_only_the_running_web_app_switches():
    assert switcher._switching_on is False
    with TestClient(app):
        assert switcher._switching_on is True
    assert switcher._switching_on is False


def test_backup_settings_are_checked(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("LLM_MODEL", GROQ)
    monkeypatch.setenv("GROQ_API_KEY", "gsk-test")
    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-test")
    monkeypatch.setenv("LLM_BACKUP_PROVIDER", "nvidia")
    monkeypatch.setenv("LLM_BACKUP_MODEL", NEMOTRON)
    monkeypatch.setenv("LLM_BACKUP_REASONING_EFFORT", "none")
    assert load_config().llm_backup_provider == "nvidia"
    monkeypatch.setenv("LLM_BACKUP_PROVIDER", "groq")  # Same service: no switching.
    assert load_config().llm_backup_provider == ""
    monkeypatch.setenv("LLM_BACKUP_PROVIDER", "nvidia")
    monkeypatch.setenv("NVIDIA_API_KEY", "")
    with pytest.raises(ValueError, match="NVIDIA_API_KEY"):
        load_config()
