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

