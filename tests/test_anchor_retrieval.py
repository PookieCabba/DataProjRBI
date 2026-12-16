"""Unit tests with fake chunks for anchor-scoped rules follow-up retrieval."""

import json
from pathlib import Path

import pytest

from chat import orchestrator, sessions
from config import Config
from rag.retriever import search_with_anchors


def _test_config() -> Config:
    return Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="test-model",
        db_path=Path("data/nl2sql.db"),
        max_rows=500,
        query_timeout_seconds=10,
        rag_top_k=5,
        rag_min_score=0.55,
        rag_max_per_para=2,
        rag_expand=False,
    )


@pytest.fixture(autouse=True)
def _clean_sessions() -> None:
    sessions.clear_all()


def test_search_with_anchors_scoped_first_ordering(monkeypatch: pytest.MonkeyPatch) -> None:
    """Scoped hits >= RAG_MIN_SCORE - 0.05 appear before normal hits, deduplicated & capped."""
    cfg = _test_config()

    scoped_chunks = [
        {"id": "c42-1", "para_path": "42(1)", "pages": "42", "text": "Scoped 42(1)", "dense_score": 0.52},
        {"id": "c42-2", "para_path": "42(2)", "pages": "42", "text": "Scoped 42(2)", "dense_score": 0.51},
        {"id": "c42-3", "para_path": "42(3)", "pages": "42", "text": "Scoped 42(3)", "dense_score": 0.50},
    ]
    normal_chunks = [
        {"id": "c99-1", "para_path": "99(1)", "pages": "99", "text": "Normal 99(1)", "dense_score": 0.78},
        {"id": "c42-1", "para_path": "42(1)", "pages": "42", "text": "Scoped 42(1)", "dense_score": 0.52},
        {"id": "c10-1", "para_path": "10(1)", "pages": "10", "text": "Normal 10(1)", "dense_score": 0.70},
    ]

    def fake_search(question: str, **kwargs: object) -> list[dict[str, object]]:
        if kwargs.get("restrict_top_level"):
            assert kwargs.get("k") == 6
            return scoped_chunks
        return normal_chunks

    monkeypatch.setattr("rag.retriever.search", fake_search)

    results = search_with_anchors("follow-up question", anchor_paras=["42"], config=cfg)
    ids = [r["id"] for r in results]
    # Scoped 42(1) and 42(2) come first; 42(3) is dropped by rag_max_per_para=2; 99(1), 10(1) follow
    assert ids[:2] == ["c42-1", "c42-2"]
    assert "c42-3" not in ids
    assert "c99-1" in ids
    assert "c10-1" in ids


def test_search_with_anchors_falls_back_when_scoped_empty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Falls back to normal search when scoped search returns empty or below threshold."""
    cfg = _test_config()
    normal_chunks = [
        {"id": "c10-1", "para_path": "10(1)", "pages": "10", "text": "Normal 10(1)", "dense_score": 0.72},
    ]

    def fake_search(question: str, **kwargs: object) -> list[dict[str, object]]:
        if kwargs.get("restrict_top_level"):
            return []
        return normal_chunks

    monkeypatch.setattr("rag.retriever.search", fake_search)
    results = search_with_anchors("follow-up question", anchor_paras=["42"], config=cfg)
    assert results == normal_chunks


def test_orchestrator_no_restriction_on_first_turn_and_uses_anchors_on_followup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """First-turn rules question passes anchor_paras=None; follow-up passes topic_state.anchor_paras."""
    cfg = _test_config()
    seen_anchors: list[object] = []

    def fake_router(system_prompt: str, user_prompt: str, **kwargs: object) -> str:
        if len(seen_anchors) == 0:
            return json.dumps(
                {
                    "route": "rules",
                    "standalone_question": "What are periodic KYC updation rules?",
                    "sub_questions": [],
                    "is_new_topic": True,
                    "reason": "first turn",
                }
            )
        return json.dumps(
            {
                "route": "rules",
                "standalone_question": "What about high-risk customers for periodic KYC updation?",
                "sub_questions": [],
                "is_new_topic": False,
                "reason": "follow-up",
            }
        )

    def fake_rag_answer(question: str, **kwargs: object) -> dict[str, object]:
        seen_anchors.append(kwargs.get("anchor_paras"))
        return {
            "answer": "Periodic updation rules [Para 38(1), p. 38].",
            "citations": [{"para_path": "38(1)", "pages": "38"}],
            "coverage": "full",
            "reason": "ok",
            "chunks_used": [{"para_path": "38(1)", "pages": "38", "text": "Chunk text"}],
        }

    monkeypatch.setattr("chat.router.generate", fake_router)
    monkeypatch.setattr("chat.orchestrator.rag_answer", fake_rag_answer)

    orchestrator.handle("s-anc", "What are periodic KYC updation rules?", config=cfg)
    orchestrator.handle("s-anc", "what about high-risk customers?", config=cfg)

    assert seen_anchors[0] is None
    assert seen_anchors[1] == ["38"]

