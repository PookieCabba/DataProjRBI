"""Empty LLM replies become errors and are retried once; httpx network errors are retried."""

import dataclasses

import httpx
import pytest

from config import load_config
import llm.client as client
from llm.client import LLMEmptyResponseError, generate
from rag.answerer import _parse_llm_json, classify_llm_error, user_message_for_error_reason


class _FakeResp:
    def __init__(self, content: str, finish_reason: str = "stop") -> None:
        self.status_code = 200
        self.headers = {}
        self.text = ""
        self._data = {
            "choices": [{"message": {"content": content}, "finish_reason": finish_reason}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 386, "total_tokens": 396},
        }

    def json(self):
        return self._data

    def raise_for_status(self) -> None:
        return None


@pytest.fixture
def groq_cfg(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(client.time, "sleep", lambda s: None)
    return dataclasses.replace(
        load_config(), llm_provider="groq", llm_model="test-model", llm_reasoning_effort=None
    )


def test_empty_reply_is_retried_once_with_bigger_cap(monkeypatch, tmp_path, groq_cfg):
    sent_caps = []
    replies = [_FakeResp(""), _FakeResp('{"answer": "ok"}')]

    def fake_post(url, headers, json, timeout):
        sent_caps.append(json.get("max_tokens"))
        return replies.pop(0)

    monkeypatch.setattr(client.httpx, "post", fake_post)
    out = generate("sys", "user", config=groq_cfg, log_path=tmp_path / "log.jsonl", max_output_tokens=3000)
    assert out == '{"answer": "ok"}'
    assert sent_caps == [3000, 6000]


def test_two_empty_replies_raise_and_classify(monkeypatch, tmp_path, groq_cfg):
    monkeypatch.setattr(client.httpx, "post", lambda url, headers, json, timeout: _FakeResp("", "length"))
    with pytest.raises(LLMEmptyResponseError) as info:
        generate("sys", "user", config=groq_cfg, log_path=tmp_path / "log.jsonl", max_output_tokens=3000)
    assert info.value.finish_reason == "length"
    assert classify_llm_error(info.value) == "empty_response"
    assert "empty" in user_message_for_error_reason("empty_response").lower()


def _reply_with_reasoning(reasoning: str, finish_reason: str = "stop") -> _FakeResp:
    resp = _FakeResp("", finish_reason)
    resp.json()["choices"][0]["message"]["reasoning"] = reasoning
    return resp


def test_json_answer_in_reasoning_field_is_used_without_a_retry(monkeypatch, tmp_path, groq_cfg):
    action = '{"action":"run_sql","sql":"SELECT 1","extra":{"a":[1]}}'
    replies = [_reply_with_reasoning(f"Use {{H, M}} categories. We need SQL.{action}")]
    monkeypatch.setattr(client.httpx, "post", lambda url, headers, json, timeout: replies.pop(0))
    assert generate("sys", "user", config=groq_cfg, log_path=tmp_path / "log.jsonl") == action


@pytest.mark.parametrize(
    ("reasoning", "finish_reason"),
    [
        ("We should ask the notebook first.", "stop"),
        ('Maybe {"action":"finish"} but first check the schema.', "stop"),
        ('We need SQL.{"action":"run_sql","sql":"SEL', "stop"),
        ('We need SQL.{"action":"run_sql"}', "length"),
    ],
)
def test_unfinished_reasoning_is_never_used_as_the_answer(
    monkeypatch, tmp_path, groq_cfg, reasoning, finish_reason
):
    monkeypatch.setattr(
        client.httpx,
        "post",
        lambda url, headers, json, timeout: _reply_with_reasoning(reasoning, finish_reason),
    )
    with pytest.raises(LLMEmptyResponseError):
        generate("sys", "user", config=groq_cfg, log_path=tmp_path / "log.jsonl")


def test_connect_error_is_retried(monkeypatch, tmp_path, groq_cfg):
    attempts = {"n": 0}

    def fake_post(url, headers, json, timeout):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise httpx.ConnectError("boom")
        return _FakeResp("hello")

    monkeypatch.setattr(client.httpx, "post", fake_post)
    assert generate("sys", "user", config=groq_cfg, log_path=tmp_path / "log.jsonl") == "hello"
    assert attempts["n"] == 2


def test_httpx_errors_are_classified():
    assert classify_llm_error(httpx.ReadTimeout("t")) == "timeout"
    assert classify_llm_error(httpx.ConnectError("c")) == "service_busy"


def test_parse_empty_string_is_error_not_none():
    answer, cited, coverage, parts, truncated = _parse_llm_json("")
    assert coverage == "error"
    assert cited == []
    assert truncated is False
