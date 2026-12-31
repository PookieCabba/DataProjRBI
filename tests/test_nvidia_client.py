"""The NVIDIA (Nemotron) service uses the same client code as Groq, with its own address and key."""

import dataclasses

import httpx
import pytest

from config import load_config
import llm.client as client
from llm.client import LLMConfigError, LLMRateLimitError, generate

MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"


def _reply(status: int = 200, message: dict | None = None, text: str = "") -> httpx.Response:
    request = httpx.Request("POST", "https://example.test")
    if message is None:
        return httpx.Response(status, text=text, request=request)
    body = {
        "choices": [{"message": message, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10},
    }
    return httpx.Response(status, json=body, request=request)


@pytest.fixture
def service(monkeypatch, tmp_path):
    """Return a function that answers ``generate`` with fixed replies and records what was sent."""
    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-test")
    monkeypatch.setenv("GROQ_API_KEY", "gsk-test")
    monkeypatch.setattr(client, "_drop_reasoning_effort", False)
    waits: list[float] = []
    monkeypatch.setattr(client.time, "sleep", waits.append)
    base = load_config()

    def run(*replies: httpx.Response, provider: str = "nvidia"):
        sent: list[dict] = []
        queue = list(replies)

        def fake_post(url, headers, json, timeout):
            sent.append({"url": url, "headers": headers, "json": dict(json), "timeout": timeout})
            return queue.pop(0)

        monkeypatch.setattr(client.httpx, "post", fake_post)
        cfg = dataclasses.replace(
            base, llm_provider=provider, llm_model=MODEL, llm_reasoning_effort="low"
        )
        return (
            lambda: generate("sys", "user", config=cfg, log_path=tmp_path / "log.jsonl"),
            sent,
            waits,
        )

    return run


def test_nvidia_uses_its_own_address_and_key(service):
    ask, sent, _ = service(_reply(message={"content": "OK", "reasoning_content": "thinking"}))
    assert ask() == "OK"
    assert sent[0]["url"] == "https://integrate.api.nvidia.com/v1/chat/completions"
    assert sent[0]["headers"]["Authorization"] == "Bearer nvapi-test"
    assert sent[0]["json"]["model"] == MODEL
    assert sent[0]["json"]["stream"] is False
    assert sent[0]["json"]["reasoning_effort"] == "low"
    assert client.get_last_usage()["total_tokens"] == 10


def test_groq_request_is_unchanged(service):
    ask, sent, _ = service(_reply(message={"content": "OK"}), provider="groq")
    assert ask() == "OK"
    assert sent[0]["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert sent[0]["headers"]["Authorization"] == "Bearer gsk-test"
    assert set(sent[0]["json"]) == {"model", "messages", "temperature", "reasoning_effort"}
    assert sent[0]["timeout"] == 30.0


def test_nvidia_waits_and_tries_again(service):
    ask, sent, waits = service(
        _reply(429, text="Too Many Requests"), _reply(202), _reply(message={"content": "OK"})
    )
    assert ask() == "OK"
    assert len(sent) == 3
    assert waits[0] == 15.0


def test_nvidia_limit_and_bad_key_are_reported(service):
    ask, _, _ = service(*[_reply(429, text="Too Many Requests") for _ in range(4)])
    with pytest.raises(LLMRateLimitError, match="NVIDIA"):
        ask()
    ask, sent, _ = service(_reply(401, text="bad key"))
    with pytest.raises(LLMConfigError, match="NVIDIA"):
        ask()
    assert len(sent) == 1


def test_nvidia_json_in_the_reasoning_field_is_used(service):
    message = {"content": None, "reasoning_content": 'I will finish. {"action": "finish"}'}
    ask, sent, _ = service(_reply(message=message))
    assert ask() == '{"action": "finish"}'
    assert len(sent) == 1


def test_missing_closing_brackets_are_added(service):
    rule = '{"para_path": "42(1)", "statement": "at least once in every 10 years {see [42]"}'
    ask, _, _ = service(_reply(message={"content": '{"rules": [' + rule + "]"}))  # As Nemotron sent it.
    assert ask() == '{"rules": [' + rule + "]}"
    for unchanged in ('{"ok": true}', "Use [42(1)", '{"rules": [}', '{"answer": "cut of', '{"answer":'):
        ask, _, _ = service(_reply(message={"content": unchanged}))
        assert ask() == unchanged


def test_bracket_missing_in_the_middle_is_added(service):
    part = '{"question_part": "Cash?", "covered": true, "answer": "No. [Para 75(1), p. 72]"}'
    end = '"answer": "No: use a cheque, [Para 75(1), p. 72]", "cited_paras": ["75(1)"], "coverage": "full"}'
    ask, _, _ = service(_reply(message={"content": '{"parts": [' + part + ", " + end}))  # As Nemotron sent it.
    assert ask() == '{"parts": [' + part + "], " + end
    for unchanged in ('{"parts": ["a": 1}', '{"a": [1, "b": 2]}', '{"a": {"b": [1, 2], "c": 3}}'):
        ask, _, _ = service(_reply(message={"content": unchanged}))
        assert ask() == unchanged


def test_reply_cut_off_by_the_limit_is_not_repaired(service):
    reply = _reply(message={"content": '{"rules": []'})
    body = reply.json()
    body["choices"][0]["finish_reason"] = "length"
    ask, _, _ = service(httpx.Response(200, json=body, request=reply.request))
    assert ask() == '{"rules": []'


def test_config_asks_for_the_nvidia_key(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "nvidia")
    monkeypatch.setenv("LLM_MODEL", MODEL)
    monkeypatch.setenv("NVIDIA_API_KEY", "")
    with pytest.raises(ValueError, match="NVIDIA_API_KEY"):
        load_config()
