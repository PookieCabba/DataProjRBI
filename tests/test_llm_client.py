"""Pytest suite for llm.client optional Gemini settings and 400 fallback."""

from pathlib import Path
from types import SimpleNamespace

from google.genai import errors
import pytest

import llm.client as llm_client
from config import Config


def _test_config(thinking_budget: int | None = None) -> Config:
    return Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="gemini-test",
        db_path=Path("data/nl2sql.db"),
        max_rows=500,
        query_timeout_seconds=10,
        llm_thinking_budget=thinking_budget,
    )


def test_no_thinking_config_sent_by_default(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """When llm_thinking_budget is None, thinking_config is not sent."""
    monkeypatch.setattr(llm_client, "_drop_optional_gemini_settings", False)
    seen_configs: list[object] = []

    class FakeModels:
        def generate_content(self, model: str, contents: str, config: object) -> object:
            seen_configs.append(config)
            return SimpleNamespace(text="OK")

    monkeypatch.setattr(
        llm_client.genai, "Client", lambda api_key: SimpleNamespace(models=FakeModels())
    )

    reply = llm_client.generate(
        "sys", "usr", config=_test_config(thinking_budget=None), log_path=tmp_path / "calls.jsonl"
    )
    assert reply == "OK"
    assert len(seen_configs) == 1
    assert getattr(seen_configs[0], "thinking_config", None) is None


def test_400_invalid_argument_with_optional_settings_retries_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """400 INVALID_ARGUMENT with optional settings retries once without them and remembers fallback."""
    monkeypatch.setattr(llm_client, "_drop_optional_gemini_settings", False)
    seen_configs: list[object] = []

    class FakeModels:
        def generate_content(self, model: str, contents: str, config: object) -> object:
            seen_configs.append(config)
            if len(seen_configs) == 1:
                raise errors.APIError(
                    400, {"error": {"status": "INVALID_ARGUMENT", "message": "INVALID_ARGUMENT"}}
                )
            return SimpleNamespace(text="RECOVERED")

    monkeypatch.setattr(
        llm_client.genai, "Client", lambda api_key: SimpleNamespace(models=FakeModels())
    )

    reply = llm_client.generate(
        "sys",
        "usr",
        config=_test_config(thinking_budget=0),
        log_path=tmp_path / "calls.jsonl",
        max_output_tokens=100,
    )
    assert reply == "RECOVERED"
    assert len(seen_configs) == 2
    assert getattr(seen_configs[0], "max_output_tokens", None) == 100
    assert getattr(seen_configs[0], "thinking_config", None) is not None
    assert getattr(seen_configs[1], "max_output_tokens", None) is None
    assert getattr(seen_configs[1], "thinking_config", None) is None
    assert llm_client._drop_optional_gemini_settings is True
    assert "dropping max_output_tokens, thinking_config" in capsys.readouterr().out


def test_400_without_optional_settings_is_not_retried(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """400 INVALID_ARGUMENT without optional settings is not retried."""
    monkeypatch.setattr(llm_client, "_drop_optional_gemini_settings", False)
    calls = 0

    class FakeModels:
        def generate_content(self, model: str, contents: str, config: object) -> object:
            nonlocal calls
            calls += 1
            raise errors.APIError(
                400, {"error": {"status": "INVALID_ARGUMENT", "message": "INVALID_ARGUMENT"}}
            )

    monkeypatch.setattr(
        llm_client.genai, "Client", lambda api_key: SimpleNamespace(models=FakeModels())
    )

    with pytest.raises(errors.APIError):
        llm_client.generate(
            "sys", "usr", config=_test_config(thinking_budget=None), log_path=tmp_path / "calls.jsonl"
        )
    assert calls == 1


def _groq_config(reasoning_effort: str | None = None) -> Config:
    return Config(
        gemini_api_key="",
        llm_provider="groq",
        llm_model="qwen-test",
        db_path=Path("data/nl2sql.db"),
        max_rows=500,
        query_timeout_seconds=10,
        llm_reasoning_effort=reasoning_effort,
    )


class _FakeHttpResponse:
    def __init__(
        self,
        status_code: int,
        json_data: dict | None = None,
        text: str = "",
        headers: dict[str, str] | None = None,
    ) -> None:
        self.status_code = status_code
        self._json_data = json_data or {}
        self.text = text or (str(json_data) if json_data else "")
        self.headers = headers or {}

    def json(self) -> dict:
        return self._json_data

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def test_groq_429_waits_provider_duration_and_retries_up_to_3_times(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """On 429, Groq client sleeps the 'try again in Xs' or Retry-After duration and retries up to 3 times."""
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    sleeps: list[float] = []
    monkeypatch.setattr(llm_client.time, "sleep", lambda s: sleeps.append(round(s, 3)))

    responses = [
        _FakeHttpResponse(429, text='{"error": {"message": "Rate limit reached. Please try again in 4.25s."}}'),
        _FakeHttpResponse(429, text='{"error": {"message": "Too fast"}}', headers={"Retry-After": "6.5"}),
        _FakeHttpResponse(429, text='{"error": {"message": "Please try again in 500ms."}}'),
        _FakeHttpResponse(429, text='{"error": {"message": "Still rate limited. Please try again in 9s."}}'),
    ]
    calls = {"n": 0}

    def fake_post(*args: object, **kwargs: object) -> _FakeHttpResponse:
        idx = calls["n"]
        calls["n"] += 1
        return responses[idx]

    monkeypatch.setattr(llm_client.httpx, "post", fake_post)

    with pytest.raises(llm_client.LLMRateLimitError) as exc_info:
        llm_client.generate("sys", "usr", config=_groq_config(), log_path=tmp_path / "calls.jsonl")

    assert calls["n"] == 4  # 1 initial + 3 retries
    assert sleeps == [4.25, 6.5, 0.5]
    assert exc_info.value.exhausted_retries is True


def test_groq_reasoning_effort_sent_only_when_set_and_dropped_on_400(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """reasoning_effort is omitted by default, sent when configured, and dropped+retried on HTTP 400."""
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    monkeypatch.setattr(llm_client, "_drop_reasoning_effort", False)
    seen_payloads: list[dict] = []

    def fake_post(url: str, headers: dict, json: dict, timeout: float) -> _FakeHttpResponse:
        seen_payloads.append(dict(json))
        if "reasoning_effort" in json:
            return _FakeHttpResponse(400, text='{"error": "reasoning_effort unsupported"}')
        return _FakeHttpResponse(
            200,
            json_data={
                "choices": [{"message": {"content": "OK"}}],
                "usage": {"prompt_tokens": 50, "completion_tokens": 10, "total_tokens": 60},
            },
            headers={"x-ratelimit-limit-tokens": "12000"},
        )

    monkeypatch.setattr(llm_client.httpx, "post", fake_post)

    # 1) Unset -> not sent
    reply_unset = llm_client.generate(
        "sys", "usr", config=_groq_config(reasoning_effort=None), log_path=tmp_path / "calls.jsonl"
    )
    assert reply_unset == "OK"
    assert "reasoning_effort" not in seen_payloads[0]
    assert llm_client.get_last_usage() == {"prompt_tokens": 50, "completion_tokens": 10, "total_tokens": 60}
    assert llm_client.get_observed_tpm_limit() == 12000

    # 2) Set -> sent first, gets 400, drops reasoning_effort and retries
    seen_payloads.clear()
    reply_set = llm_client.generate(
        "sys", "usr", config=_groq_config(reasoning_effort="low"), log_path=tmp_path / "calls.jsonl"
    )
    assert reply_set == "OK"
    assert len(seen_payloads) == 2
    assert seen_payloads[0]["reasoning_effort"] == "low"
    assert "reasoning_effort" not in seen_payloads[1]
    assert llm_client._drop_reasoning_effort is True


def test_groq_401_and_404_raise_non_retryable_config_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Missing key, 401, and 404 raise LLMConfigError immediately without retry."""
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(llm_client.LLMConfigError):
        llm_client.generate("sys", "usr", config=_groq_config(), log_path=tmp_path / "calls.jsonl")

    monkeypatch.setenv("GROQ_API_KEY", "gsk_bad")
    calls = {"n": 0}

    def fake_404(*args: object, **kwargs: object) -> _FakeHttpResponse:
        calls["n"] += 1
        return _FakeHttpResponse(404, text='{"error": {"code": "model_not_found"}}')

    monkeypatch.setattr(llm_client.httpx, "post", fake_404)
    with pytest.raises(llm_client.LLMConfigError):
        llm_client.generate("sys", "usr", config=_groq_config(), log_path=tmp_path / "calls.jsonl")
    assert calls["n"] == 1


def test_groq_429_over_60s_raises_daily_limit_immediately_without_sleeping(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A 429 asking to wait >60s raises immediately with daily_limit_reached=True and does not sleep."""
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    sleeps: list[float] = []
    monkeypatch.setattr(llm_client.time, "sleep", lambda s: sleeps.append(s))

    monkeypatch.setattr(
        llm_client.httpx,
        "post",
        lambda *args, **kwargs: _FakeHttpResponse(
            429,
            text='{"error": {"message": "Rate limit reached. Please try again in 2m30s."}}',
        ),
    )

    with pytest.raises(llm_client.LLMRateLimitError) as exc_info:
        llm_client.generate("sys", "usr", config=_groq_config(), log_path=tmp_path / "calls.jsonl")

    assert sleeps == []
    assert exc_info.value.daily_limit_reached is True
    assert exc_info.value.exhausted_retries is True
    assert llm_client.was_daily_limit_reached() is True

