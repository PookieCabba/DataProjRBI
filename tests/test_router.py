"""Pytest suite for chat.router (mock LLM, zero real API calls)."""

import json
from pathlib import Path

import pytest

from chat.router import route_question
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


def test_route_question_normal_json(monkeypatch: pytest.MonkeyPatch) -> None:
    """Parses normal JSON and verifies no sample values appear in system prompt."""
    captured: dict[str, str] = {}

    def fake_generate(
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        config: Config | None = None,
    ) -> str:
        captured["system"] = system_prompt
        captured["user"] = user_prompt
        return json.dumps(
            {
                "route": "rules",
                "standalone_question": "What are the periodic KYC updation intervals?",
                "sub_questions": ["periodic KYC updation intervals", "extra2", "extra3", "extra4"],
                "reason": "Asks about RBI KYC policy.",
            }
        )

    monkeypatch.setattr("chat.router.generate", fake_generate)

    res = route_question("What are the periodic KYC updation intervals?", config=_test_config())
    assert res["route"] == "rules"
    assert res["standalone_question"] == "What are the periodic KYC updation intervals?"
    assert len(res["sub_questions"]) == 3
    assert res["reason"] == "Asks about RBI KYC policy."
    assert "Samples:" not in captured["system"]
    assert "CUST_GENDER" in captured["system"]


def test_route_question_fenced_json(monkeypatch: pytest.MonkeyPatch) -> None:
    """Strips markdown fences around JSON."""
    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: (
            '```json\n{"route": "data", "standalone_question": "Count customers", '
            '"sub_questions": ["should be cleared"], "reason": "DB count"}\n```'
        ),
    )

    res = route_question("Count customers", config=_test_config())
    assert res["route"] == "data"
    assert res["sub_questions"] == []
    assert res["reason"] == "DB count"


def test_route_question_garbage_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    """Falls back cleanly to rules or data with reason='fallback' on garbage output or error."""
    monkeypatch.setattr("chat.router.generate", lambda *args, **kwargs: "not valid json!!!")

    res_rules = route_question("What is V-CIP?", config=_test_config())
    assert res_rules["route"] == "rules"
    assert res_rules["reason"] == "fallback"

    res_data = route_question("How many customers have a minor flag?", config=_test_config())
    assert res_data["route"] == "data"
    assert res_data["reason"] == "fallback"

    def boom(*args: object, **kwargs: object) -> str:
        raise RuntimeError("network error")

    monkeypatch.setattr("chat.router.generate", boom)
    res_err = route_question("Explain CKYCR", config=_test_config())
    assert res_err["route"] == "rules"
    assert res_err["reason"] == "fallback"


def test_route_question_trims_history_to_6_turns(monkeypatch: pytest.MonkeyPatch) -> None:
    """Only the last 6 history turns are included in the prompt."""
    captured: dict[str, str] = {}

    def fake_generate(
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        config: Config | None = None,
    ) -> str:
        captured["user"] = user_prompt
        return json.dumps(
            {
                "route": "data",
                "standalone_question": "How many minors are in Mumbai?",
                "sub_questions": [],
                "reason": "Follow-up",
            }
        )

    monkeypatch.setattr("chat.router.generate", fake_generate)

    history = [{"role": "user" if i % 2 == 0 else "assistant", "content": f"turn-{i}"} for i in range(10)]
    res = route_question("and for minors?", history=history, config=_test_config())

    assert res["standalone_question"] == "How many minors are in Mumbai?"
    for old_idx in range(4):
        assert f"turn-{old_idx}" not in captured["user"]
    for kept_idx in range(4, 10):
        assert f"turn-{kept_idx}" in captured["user"]


def test_route_question_renders_history_route_and_handles_missing_route(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assistant turn routes appear as [route=...] and missing routes still work."""
    captured: list[str] = []

    def fake_generate(
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        config: Config | None = None,
    ) -> str:
        captured.append(user_prompt)
        return json.dumps(
            {
                "route": "rules",
                "standalone_question": "What about senior citizens?",
                "sub_questions": ["senior citizens"],
                "reason": "Follow-up",
            }
        )

    monkeypatch.setattr("chat.router.generate", fake_generate)

    with_route_history = [
        {"role": "user", "content": "What PAN relaxations exist for minors?"},
        {"role": "assistant", "content": "Guardian rules apply.", "route": "rules"},
    ]
    route_question("what about senior citizens?", history=with_route_history, config=_test_config())
    assert "assistant: [route=rules] Guardian rules apply." in captured[0]

    without_route_history = [
        {"role": "user", "content": "What PAN relaxations exist for minors?"},
        {"role": "assistant", "content": "Guardian rules apply."},
    ]
    res = route_question(
        "what about senior citizens?", history=without_route_history, config=_test_config()
    )
    assert res["route"] == "rules"
    assert "assistant: Guardian rules apply." in captured[1]
    assert "[route=" not in captured[1]


def test_route_question_system_prompt_contains_routing_rules(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Rendered system prompt includes out_of_scope and both-vs-data rules."""
    captured: dict[str, str] = {}

    def fake_generate(
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        config: Config | None = None,
    ) -> str:
        captured["system"] = system_prompt
        return json.dumps(
            {
                "route": "out_of_scope",
                "standalone_question": "What is CRR?",
                "sub_questions": [],
                "reason": "Outside KYC/AML Directions.",
            }
        )

    monkeypatch.setattr("chat.router.generate", fake_generate)
    route_question("What is CRR?", config=_test_config())

    assert "other RBI topics such as repo rate" in captured["system"]
    assert "plain count, list, or breakdown of our customers or database" in captured["system"]
    assert "For compound questions" in captured["system"]


def test_router_prompt_compact_schema_and_under_600_instruction_tokens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Router uses table+columns-only schema, <=8 examples, and <600 instruction tokens."""
    from chat.context import estimate_tokens
    from chat.router import _ROUTER_SYSTEM_PROMPT_TEMPLATE

    captured: dict[str, str] = {}

    def fake_generate(
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        config: Config | None = None,
    ) -> str:
        captured["system"] = system_prompt
        return json.dumps(
            {
                "route": "data",
                "standalone_question": "Count customers",
                "sub_questions": [],
                "reason": "ok",
            }
        )

    monkeypatch.setattr("chat.router.generate", fake_generate)
    route_question("Count customers", config=_test_config())

    sys_prompt = captured["system"]
    assert "Table: customer (UCIC," in sys_prompt
    assert "Allowed values:" not in sys_prompt
    assert "Samples:" not in sys_prompt

    inst_only = _ROUTER_SYSTEM_PROMPT_TEMPLATE.split("Examples:")[0].replace(
        "{schema_no_samples}", ""
    )
    assert estimate_tokens(inst_only) < 600


def test_router_prompt_names_the_payment_rules() -> None:
    """The Directions also cover demand drafts, cheques and wire transfers (paras 67 to 75)."""
    from chat.router import _ROUTER_SYSTEM_PROMPT_TEMPLATE

    rules_line = next(line for line in _ROUTER_SYSTEM_PROMPT_TEMPLATE.splitlines() if line.startswith('- "rules"'))
    for topic in ("demand drafts", "cheques", "wire transfers"):
        assert topic in rules_line

