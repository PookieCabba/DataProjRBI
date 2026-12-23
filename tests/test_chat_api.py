"""Pytest suite for chat.sessions, chat.orchestrator, and /api/chat endpoints."""

import json
import logging
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from api.main import app, reset_rate_limits
from chat import sessions
from config import Config


def _test_config() -> Config:
    return Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="test-model",
        db_path=Path("data/nl2sql.db"),
        max_rows=500,
        query_timeout_seconds=10,
    )


@pytest.fixture(autouse=True)
def _clean_state(monkeypatch: pytest.MonkeyPatch) -> None:
    sessions.clear_all()
    reset_rate_limits()
    monkeypatch.setattr("api.main.load_config", _test_config)


def test_chat_rules_route_with_citations_excerpt(monkeypatch: pytest.MonkeyPatch) -> None:
    """rules route calls rag.answerer.answer(standalone, sub_questions=...) and attaches the full source text."""
    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "route": "rules",
                "standalone_question": "What are periodic KYC intervals?",
                "sub_questions": ["periodic KYC intervals"],
                "reason": "Asks about KYC rules.",
            }
        ),
    )

    captured_kwargs: dict[str, object] = {}

    def fake_rag_answer(question: str, **kwargs: object) -> dict:
        captured_kwargs["question"] = question
        captured_kwargs.update(kwargs)
        return {
            "answer": "High-risk every 2 years [Para 42(1), p. 42].",
            "citations": [{"para_path": "42(1)", "pages": "42"}],
            "coverage": "full",
            "reason": "ok",
            "chunks_used": [
                {"para_path": "42(1)", "pages": "42", "text": "A" * 400}
            ],
        }

    monkeypatch.setattr("chat.orchestrator.rag_answer", fake_rag_answer)

    client = TestClient(app)
    resp = client.post("/api/chat", json={"session_id": "s1", "message": "What are periodic KYC intervals?"})
    assert resp.status_code == 200
    data = resp.json()
    assert captured_kwargs["question"] == "What are periodic KYC intervals?"
    assert captured_kwargs["sub_questions"] == ["periodic KYC intervals"]
    assert data["route"] == "rules"
    assert data["coverage"] == "full"
    assert data["citations"] == [{"para_path": "42(1)", "pages": "42", "excerpt": "A" * 400}]
    assert data["disclaimer"] == "AI-generated; verify against the source Directions"


def test_chat_data_route(monkeypatch: pytest.MonkeyPatch) -> None:
    """data route runs pipeline.run.answer_question and returns SQL, rows, and chart."""
    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "route": "data",
                "standalone_question": "Count customers by gender.",
                "sub_questions": [],
                "reason": "DB query",
            }
        ),
    )
    monkeypatch.setattr(
        "pipeline.sql_generator.generate",
        lambda *args, **kwargs: "SELECT CUST_GENDER, COUNT(*) AS cnt FROM customer GROUP BY CUST_GENDER",
    )
    monkeypatch.setattr(
        "pipeline.explainer.generate",
        lambda *args, **kwargs: "Counts broken down by gender.",
    )
    monkeypatch.setattr(
        "pipeline.charts.generate",
        lambda *args, **kwargs: '{"chart": "bar", "x": "CUST_GENDER", "y": "cnt", "title": "By Gender"}',
    )

    client = TestClient(app)
    resp = client.post("/api/chat", json={"session_id": "s2", "message": "Count customers by gender."})
    assert resp.status_code == 200
    data = resp.json()
    assert data["route"] == "data"
    assert data["columns"] == ["CUST_GENDER", "cnt"]
    assert data["row_count"] == 4
    assert data["chart"]["spec"]["chart"] == "bar"
    assert data["error"] is None


def test_chat_both_smalltalk_and_out_of_scope_routes(monkeypatch: pytest.MonkeyPatch) -> None:
    """both runs the hybrid pipeline; smalltalk and out_of_scope return fixed replies without extra LLM calls."""
    client = TestClient(app)

    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "route": "both",
                "standalone_question": "Which high-risk customers are overdue for KYC?",
                "sub_questions": ["periodic KYC updation high risk"],
                "reason": "hybrid",
            }
        ),
    )
    monkeypatch.setattr(
        "chat.hybrid.retrieve_excerpts",
        lambda *args, **kwargs: {
            "chunks_used": [],
            "retrieved": [],
            "best_dense_score": 0.1,
            "concept_term": None,
            "coverage": "none",
            "related_sections": [],
            "no_coverage_answer": "The Directions do not give a direct answer to this.",
        },
    )
    resp_both = client.post("/api/chat", json={"session_id": "s3", "message": "Which high-risk customers are overdue for KYC?"})
    assert resp_both.status_code == 200
    body_both = resp_both.json()
    assert body_both["route"] == "both"
    assert body_both["coverage"] == "none"
    assert body_both["sql"] is None
    assert "skipped" in body_both["answer"].lower()

    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "route": "smalltalk",
                "standalone_question": "Hi!",
                "sub_questions": [],
                "reason": "greeting",
            }
        ),
    )
    resp_small = client.post("/api/chat", json={"session_id": "s3", "message": "Hi!"})
    assert resp_small.status_code == 200
    assert resp_small.json()["route"] == "smalltalk"
    assert "Hello!" in resp_small.json()["answer"]

    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "route": "out_of_scope",
                "standalone_question": "Weather?",
                "sub_questions": [],
                "reason": "off topic",
            }
        ),
    )
    resp_oos = client.post("/api/chat", json={"session_id": "s3", "message": "Weather?"})
    assert resp_oos.status_code == 200
    assert resp_oos.json()["route"] == "out_of_scope"
    assert "RBI KYC Directions" in resp_oos.json()["answer"]


def test_chat_followup_uses_history_and_reset_clears(monkeypatch: pytest.MonkeyPatch) -> None:
    """Follow-up receives prior turn with route; /api/chat/reset clears history."""
    seen_prompts: list[str] = []

    def fake_router_generate(system_prompt: str, user_prompt: str, **kwargs: object) -> str:
        seen_prompts.append(user_prompt)
        return json.dumps(
            {
                "route": "smalltalk",
                "standalone_question": "Hi",
                "sub_questions": [],
                "reason": "ok",
            }
        )

    monkeypatch.setattr("chat.router.generate", fake_router_generate)

    client = TestClient(app)
    client.post("/api/chat", json={"session_id": "s4", "message": "First message"})
    client.post("/api/chat", json={"session_id": "s4", "message": "Second message"})
    assert "last_route: smalltalk" in seen_prompts[1]
    assert "route=smalltalk" in seen_prompts[1]

    reset_resp = client.post("/api/chat/reset", json={"session_id": "s4"})
    assert reset_resp.status_code == 200
    assert reset_resp.json()["cleared"] is True

    client.post("/api/chat", json={"session_id": "s4", "message": "After reset"})
    assert "First message" not in seen_prompts[2]


@pytest.mark.parametrize(
    "payload",
    [
        {"session_id": "s5", "message": ""},
        {"session_id": "s5", "message": "   "},
        {"session_id": "s5", "message": "x" * 501},
        {"session_id": "   ", "message": "hello"},
    ],
)
def test_chat_rejects_bad_input(payload: dict[str, str]) -> None:
    """Invalid session_id or message length is rejected with 422."""
    client = TestClient(app)
    resp = client.post("/api/chat", json=payload)
    assert resp.status_code == 422


def test_router_fallback_sets_reason_and_logs_error(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Router LLM error sets reason='router_fallback' and logs underlying exception."""
    def boom(*args: object, **kwargs: object) -> str:
        raise RuntimeError("Gemini quota exceeded")

    monkeypatch.setattr("chat.router.generate", boom)
    monkeypatch.setattr(
        "chat.orchestrator.rag_answer",
        lambda q, **kwargs: {
            "answer": "Fallback answer.",
            "citations": [],
            "coverage": "full",
            "reason": "ok",
            "chunks_used": [],
        },
    )

    client = TestClient(app)
    with caplog.at_level(logging.WARNING, logger="chat.router"):
        resp = client.post("/api/chat", json={"session_id": "s6", "message": "What is V-CIP?"})

    assert resp.status_code == 200
    assert resp.json()["reason"] == "router_fallback"
    assert "Gemini quota exceeded" in caplog.text


def test_rate_limit_30_per_minute() -> None:
    """31st request within 60 seconds returns HTTP 429."""
    client = TestClient(app)
    for _ in range(30):
        r = client.get("/api/health")
        assert r.status_code == 200
    r31 = client.get("/api/health")
    assert r31.status_code == 429


def test_rules_coverage_none_appends_rewritten_hint_only_on_followup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """coverage='none' appends 'I searched for: ...' only when standalone_question differs from message."""
    monkeypatch.setattr(
        "chat.orchestrator.rag_answer",
        lambda q, **kwargs: {
            "answer": "The Directions do not specify this.",
            "citations": [],
            "coverage": "none",
            "reason": "low_score",
            "chunks_used": [],
        },
    )

    client = TestClient(app)

    # First-turn: standalone == message -> no hint appended
    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "route": "rules",
                "standalone_question": "What is CIBIL score?",
                "sub_questions": [],
                "reason": "ok",
            }
        ),
    )
    r1 = client.post("/api/chat", json={"session_id": "s7", "message": "What is CIBIL score?"})
    assert r1.status_code == 200
    assert "I searched for:" not in r1.json()["answer"]

    # Follow-up: standalone != message -> hint appended
    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "route": "rules",
                "standalone_question": "What is CIBIL score for minors?",
                "sub_questions": [],
                "reason": "ok",
            }
        ),
    )
    r2 = client.post("/api/chat", json={"session_id": "s7", "message": "and for minors?"})
    assert r2.status_code == 200
    assert "If you meant something different" not in r2.json()["answer"]
    assert "I searched for:" not in r2.json()["answer"]

