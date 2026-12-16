"""Mocked unit tests for LLM error classification, 3s single retry, no history pollution, and 140-char excerpts."""

import json
import logging
from pathlib import Path

import pytest

from chat import orchestrator, sessions
from config import Config
from rag.answerer import (
    AI_BUSY_MESSAGE,
    AI_ERROR_MESSAGE,
    AI_NOT_CONFIGURED_MESSAGE,
    answer as rag_answer,
)


def _test_config() -> Config:
    return Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="test-model",
        db_path=Path("data/nl2sql.db"),
        max_rows=500,
        query_timeout_seconds=10,
        rag_min_score=0.55,
    )


@pytest.fixture(autouse=True)
def _clean_sessions() -> None:
    sessions.clear_all()
    orchestrator._last_related_sections.clear()


class _StatusError(Exception):
    def __init__(self, message: str, code: int) -> None:
        super().__init__(message)
        self.code = code


@pytest.mark.parametrize(
    ("exc", "expected_reason", "expected_message", "expected_attempts", "expected_sleeps"),
    [
        (_StatusError("429 Too Many Requests", 429), "rate_limited", AI_BUSY_MESSAGE, 2, [3.0]),
        (_StatusError("503 Service Unavailable", 503), "service_busy", AI_ERROR_MESSAGE, 2, [3.0]),
        (TimeoutError("Request timed out"), "timeout", AI_BUSY_MESSAGE, 2, [3.0]),
        (RuntimeError("Unexpected parse failure"), "llm_error", AI_ERROR_MESSAGE, 1, []),
        (_StatusError("401 Invalid API key", 401), "config_error", AI_NOT_CONFIGURED_MESSAGE, 1, []),
        (_StatusError("404 Model decommissioned not found", 404), "config_error", AI_NOT_CONFIGURED_MESSAGE, 1, []),
    ],
)
def test_rag_error_classes_retry_and_message_mapping(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    exc: Exception,
    expected_reason: str,
    expected_message: str,
    expected_attempts: int,
    expected_sleeps: list[float],
) -> None:
    """Busy message is used only for 429/timeout; 401/404 are config errors logged with real cause."""
    sleeps: list[float] = []
    calls = {"n": 0}

    monkeypatch.setattr("rag.answerer.time.sleep", lambda s: sleeps.append(s))
    monkeypatch.setattr(
        "rag.answerer.search",
        lambda *args, **kwargs: [
            {
                "para_path": "38(1)",
                "pages": "38",
                "text": "Periodic updation.",
                "dense_score": 0.85,
                "refs": [],
            }
        ],
    )

    def failing_generate(*args: object, **kwargs: object) -> str:
        calls["n"] += 1
        raise exc

    monkeypatch.setattr("rag.answerer.generate", failing_generate)

    with caplog.at_level(logging.WARNING):
        res = rag_answer("What is periodic updation?", config=_test_config())
    assert res["coverage"] == "error"
    assert res["reason"] == expected_reason
    assert res["answer"] == expected_message
    if expected_reason not in {"rate_limited", "timeout"}:
        assert res["answer"] != AI_BUSY_MESSAGE
    assert "llm error" not in res["answer"].lower()
    assert calls["n"] == expected_attempts
    assert sleeps == expected_sleeps
    assert str(exc) in caplog.text


def test_no_history_or_topic_pollution_on_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """A failed turn is never stored in session history or context/topic_state."""
    cfg = _test_config()
    monkeypatch.setattr("rag.answerer.time.sleep", lambda s: None)

    # First turn succeeds
    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "route": "rules",
                "standalone_question": "What are Video KYC rules?",
                "sub_questions": ["Video KYC rules"],
                "is_new_topic": True,
                "reason": "ok",
            }
        ),
    )
    monkeypatch.setattr(
        "chat.orchestrator.rag_answer",
        lambda *args, **kwargs: {
            "answer": "Video KYC requires live audio-visual interaction [Para 18(1), p. 18].",
            "citations": [{"para_path": "18(1)", "pages": "18"}],
            "coverage": "full",
            "reason": "ok",
            "chunks_used": [{"para_path": "18(1)", "pages": "18", "text": "Video KYC text"}],
        },
    )
    ok_resp = orchestrator.handle("s-pollute", "What are Video KYC rules?", config=cfg)
    assert ok_resp.coverage == "full"
    assert len(sessions.get_history("s-pollute")) == 2
    ctx_before = sessions.get_context("s-pollute")
    assert ctx_before.topic_state["subject"] == "What are Video KYC rules?"
    assert ctx_before.topic_state["anchor_paras"] == ["18"]

    # Second turn fails with 429 rate_limited
    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "route": "rules",
                "standalone_question": "What are wire transfer rules?",
                "sub_questions": ["wire transfer"],
                "is_new_topic": True,
                "reason": "new topic",
            }
        ),
    )
    monkeypatch.setattr(
        "chat.orchestrator.rag_answer",
        lambda *args, **kwargs: {
            "answer": AI_BUSY_MESSAGE,
            "citations": [],
            "related_sections": [],
            "coverage": "error",
            "reason": "rate_limited",
            "chunks_used": [],
        },
    )

    err_resp = orchestrator.handle("s-pollute", "What are wire transfer rules?", config=cfg)
    assert err_resp.coverage == "error"
    assert err_resp.reason == "rate_limited"
    assert err_resp.answer == AI_BUSY_MESSAGE
    assert "llm error" not in err_resp.answer.lower()

    # History and topic_state must remain untouched
    assert len(sessions.get_history("s-pollute")) == 2
    ctx_after = sessions.get_context("s-pollute")
    assert ctx_after.topic_state["subject"] == "What are Video KYC rules?"
    assert ctx_after.topic_state["anchor_paras"] == ["18"]


def test_related_sections_excerpt_strips_breadcrumb_and_heading_and_caps_250(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """related_sections excerpts show up to 250 chars of clause body, not breadcrumb/heading."""
    cfg = Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="test-model",
        db_path=Path("data/nl2sql.db"),
        max_rows=500,
        query_timeout_seconds=10,
        rag_min_score=0.80,
    )
    body_text = (
        "Regulated Entities shall undertake Customer Due Diligence when establishing "
        "an account-based relationship or carrying out specified transactions beyond thresholds."
    )
    fake_chunk = {
        "para_path": "14(1)",
        "pages": "14",
        "section": "Customer Due Diligence",
        "text": f"RBI KYC Directions 2025 | Chapter IV | Customer Due Diligence | Para 14(1)\nCustomer Due Diligence\n{body_text}",
        "dense_score": 0.65,
    }
    monkeypatch.setattr("rag.answerer.search", lambda *args, **kwargs: [fake_chunk])

    res = rag_answer("Unrelated question", config=cfg)
    assert res["coverage"] == "none"
    sec = res["related_sections"][0]
    assert "RBI KYC Directions 2025" not in sec["excerpt"]
    assert not sec["excerpt"].startswith("Customer Due Diligence")
    assert sec["excerpt"].startswith("Regulated Entities shall undertake")
    assert len(sec["excerpt"]) <= 250


def test_orchestrator_surfaces_config_error_from_router_and_logs_real_cause(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Missing/invalid key or 404 model during routing returns AI_NOT_CONFIGURED_MESSAGE and logs cause."""
    cfg = _test_config()
    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            _StatusError("Model 'bad-model' does not exist (HTTP 404)", 404)
        ),
    )

    with caplog.at_level(logging.ERROR):
        resp = orchestrator.handle("s-cfg", "What are KYC rules?", config=cfg)

    assert resp.coverage == "error"
    assert resp.reason == "config_error"
    assert resp.answer == AI_NOT_CONFIGURED_MESSAGE
    assert resp.error == AI_NOT_CONFIGURED_MESSAGE
    assert "bad-model" in caplog.text

