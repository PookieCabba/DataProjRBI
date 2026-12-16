"""Mocked unit tests for compact per-turn conversation context (chat/context.py)."""

import json
from pathlib import Path

import pytest

from chat import orchestrator, sessions
from chat.context import (
    CONTEXT_MAX_TOKENS,
    MAX_OLDER_SUMMARY_WORDS,
    SessionContext,
    render_compact_context,
    update_session_context,
)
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
def _clean_sessions() -> None:
    sessions.clear_all()


def test_thirty_turn_conversation_never_exceeds_budget_and_hides_full_answer() -> None:
    """A 30-turn conversation with huge answers stays <= CONTEXT_MAX_TOKENS and omits full answers."""
    ctx = SessionContext()
    huge_second_sentence = "SENTENCE_TWO_SECRET_MARKER " + ("detail " * 300)

    for i in range(30):
        answer = f"Turn {i} first sentence summary. {huge_second_sentence}"
        update_session_context(
            ctx=ctx,
            user_message=f"User question {i} about compliance",
            standalone_question=f"Standalone question {i} regarding compliance topic {i}",
            route="rules",
            answer_text=answer,
            cited_paras=[f"{10 + i}(1)"],
            coverage="full",
            is_new_topic=(i == 0),
        )
        rendered, tokens = render_compact_context(ctx, max_tokens=CONTEXT_MAX_TOKENS)
        assert tokens <= CONTEXT_MAX_TOKENS
        assert len(rendered) <= CONTEXT_MAX_TOKENS * 4
        assert "SENTENCE_TWO_SECRET_MARKER" not in rendered

    assert len(ctx.recent_turns) == 3
    assert len(ctx.older_summary.split()) <= MAX_OLDER_SUMMARY_WORDS


def test_anchors_reset_on_new_topic() -> None:
    """anchor_paras accumulates across last 2 turns and resets when is_new_topic=True."""
    ctx = SessionContext()
    update_session_context(
        ctx=ctx,
        user_message="Video KYC for NRI",
        standalone_question="Video KYC for non-resident Indian customers",
        route="rules",
        answer_text="Paragraph 18 applies.",
        cited_paras=["18(1)", "19(2)(a)"],
        is_new_topic=True,
    )
    assert ctx.topic_state["anchor_paras"] == ["18", "19"]

    update_session_context(
        ctx=ctx,
        user_message="What about staff attestation?",
        standalone_question="Staff attestation for Video KYC",
        route="rules",
        answer_text="Paragraph 20 applies.",
        cited_paras=["20(3)"],
        is_new_topic=False,
    )
    assert ctx.topic_state["anchor_paras"] == ["18", "19", "20"]

    update_session_context(
        ctx=ctx,
        user_message="Wire transfer originator rules?",
        standalone_question="Wire transfer originator rules",
        route="rules",
        answer_text="Paragraph 52 applies.",
        cited_paras=["52(1)"],
        is_new_topic=True,
    )
    assert ctx.topic_state["anchor_paras"] == ["52"]


def test_followup_keeps_subject_and_orchestrator_returns_context_tokens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Router receives compact context with topic_state.subject and response includes context_tokens."""
    cfg = _test_config()
    captured_prompts: list[str] = []

    def fake_router_generate(
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        config: Config | None = None,
    ) -> str:
        captured_prompts.append(user_prompt)
        if len(captured_prompts) == 1:
            return json.dumps(
                {
                    "route": "rules",
                    "standalone_question": "What are periodic updation rules for high-risk customers?",
                    "sub_questions": ["periodic updation high-risk customers"],
                    "is_new_topic": True,
                    "reason": "Initial question",
                }
            )
        return json.dumps(
            {
                "route": "rules",
                "standalone_question": "What if high-risk customers fail periodic updation?",
                "sub_questions": ["high-risk customers periodic updation failure"],
                "is_new_topic": False,
                "reason": "Follow-up keeping subject",
            }
        )

    monkeypatch.setattr("chat.router.generate", fake_router_generate)
    monkeypatch.setattr(
        "chat.orchestrator.rag_answer",
        lambda q, **kwargs: {
            "answer": "First sentence answer. Second sentence that must not appear in context.",
            "citations": [{"para_path": "38(1)", "pages": "38"}],
            "coverage": "full",
            "reason": "ok",
            "chunks_used": [{"para_path": "38(1)", "pages": "38", "text": "Chunk text"}],
        },
    )

    resp1 = orchestrator.handle(
        "s-ctx", "What are periodic updation rules for high-risk customers?", config=cfg
    )
    assert resp1.context_tokens == 0

    resp2 = orchestrator.handle("s-ctx", "what if someone fails it?", config=cfg)
    assert resp2.context_tokens > 0
    assert resp2.context_tokens <= CONTEXT_MAX_TOKENS
    assert "high-risk customers" in resp2.standalone_question
    assert "Topic State:" in captured_prompts[1]
    assert "Second sentence that must not appear in context." not in captured_prompts[1]

