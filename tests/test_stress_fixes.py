"""Unit tests for stress runner config/key checks, early stop, pacing, usage tokens, and late follow-ups."""

import csv
import json
from pathlib import Path

import pytest

from chat import sessions
from config import load_config
import eval.stress.run_stress as stress
import llm.client as llm_client
from llm.client import LLMConfigError


@pytest.fixture(autouse=True)
def _clean_state() -> None:
    sessions.clear_all()
    yield
    sessions.clear_all()


def test_config_loads_reasoning_effort_and_validates(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """load_config reads optional LLM_REASONING_EFFORT (low|medium|high) and rejects invalid values."""
    empty_env = tmp_path / ".env"
    empty_env.write_text("", encoding="utf-8")
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    monkeypatch.setenv("LLM_MODEL", "llama-test")

    monkeypatch.delenv("LLM_REASONING_EFFORT", raising=False)
    assert load_config(env_path=empty_env).llm_reasoning_effort is None

    monkeypatch.setenv("LLM_REASONING_EFFORT", "Medium")
    assert load_config(env_path=empty_env).llm_reasoning_effort == "medium"

    monkeypatch.setenv("LLM_REASONING_EFFORT", "none")  # Nemotron: answer without thinking first.
    assert load_config(env_path=empty_env).llm_reasoning_effort == "none"

    monkeypatch.setenv("LLM_REASONING_EFFORT", "extreme")
    with pytest.raises(ValueError, match="LLM_REASONING_EFFORT"):
        load_config(env_path=empty_env)


def test_run_stress_uses_llm_model_from_config_and_checks_groq_key_at_start(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """run_stress checks GROQ_API_KEY at start and uses LLM_MODEL from config (not GROQ_MODEL)."""
    monkeypatch.setattr(stress, "load_dotenv", lambda *a, **kw: None)
    monkeypatch.setattr("config.load_dotenv", lambda *a, **kw: None)
    monkeypatch.setenv("LLM_MODEL", "from-config-model")
    monkeypatch.setenv("GROQ_MODEL", "ignored-groq-model")

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(LLMConfigError, match="GROQ_API_KEY"):
        stress._build_config(provider="groq", model_override=None)

    monkeypatch.setenv("GROQ_API_KEY", "gsk_present")
    cfg = stress._build_config(provider="groq", model_override=None)
    assert cfg.llm_model == "from-config-model"


def test_run_stress_stops_after_first_config_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """When a turn fails with a configuration error (e.g. 404 model), run_stress stops immediately."""
    monkeypatch.setattr(stress, "load_dotenv", lambda *a, **kw: None)
    monkeypatch.setattr("config.load_dotenv", lambda *a, **kw: None)
    monkeypatch.setenv("GROQ_API_KEY", "gsk_bad_model")
    monkeypatch.setenv("LLM_MODEL", "nonexistent-model")

    calls = {"n": 0}

    def fake_generate(*args: object, **kwargs: object) -> str:
        calls["n"] += 1
        raise LLMConfigError("Model 'nonexistent-model' not found on Groq (HTTP 404)", code=404)

    monkeypatch.setattr(llm_client, "generate", fake_generate)

    records, out_path = stress.run_stress(
        provider="groq",
        turns_a=10,
        scenarios={"a"},
        report_path=tmp_path / "abort.csv",
    )

    assert len(records) == 1
    assert calls["n"] == 1
    assert records[0].reason == "config_error"
    assert "not configured" in records[0].error.lower()
    assert out_path.exists()


def test_run_stress_paces_turns_and_logs_provider_usage_tokens_and_tpm_summary(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """--pace-seconds sleeps between turns, logs usage tokens to CSV, and summarizes avg tokens & turns/min."""
    monkeypatch.setattr(stress, "load_dotenv", lambda *a, **kw: None)
    monkeypatch.setattr("config.load_dotenv", lambda *a, **kw: None)
    monkeypatch.setenv("GROQ_API_KEY", "gsk_ok")
    monkeypatch.setenv("LLM_MODEL", "groq-model")

    sleeps: list[float] = []
    monkeypatch.setattr(stress.time, "sleep", lambda s: sleeps.append(s))

    def fake_generate(system_prompt: str, user_prompt: str, **kwargs: object) -> str:
        llm_client.record_usage(prompt_tokens=200, completion_tokens=50, total_tokens=250)
        return json.dumps(
            {
                "route": "smalltalk",
                "standalone_question": "Hi!",
                "sub_questions": [],
                "reason": "greeting",
                "is_new_topic": True,
            }
        )

    monkeypatch.setattr(llm_client, "generate", fake_generate)

    csv_path = tmp_path / "usage.csv"
    records, _ = stress.run_stress(
        provider="groq",
        turns_a=3,
        pace_seconds=2.5,
        scenarios={"a"},
        report_path=csv_path,
    )

    assert len(records) == 3
    assert sleeps == [2.5, 2.5]
    for rec in records:
        assert rec.prompt_tokens == 200
        assert rec.completion_tokens == 50
        assert rec.total_tokens == 250

    with csv_path.open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 3
    assert rows[0]["prompt_tokens"] == "200"
    assert rows[0]["completion_tokens"] == "50"
    assert rows[0]["total_tokens"] == "250"

    summary = stress.print_summary(records, csv_path, tpm_limit=5000)
    out = capsys.readouterr().out
    assert summary["avg_total_tokens"] == 250.0
    assert summary["estimated_turns_per_minute"] == 20.0
    assert "Avg tokens / turn" in out
    assert "Est. turns / minute  : 20.0 (at 5000 TPM limit)" in out


def test_late_followup_check_rules() -> None:
    """Late follow-up passes only if standalone differs & names earlier topic, routes 'sort that by age' to data, and is SKIPPED on router failure."""
    # 1) Router failed -> SKIPPED
    skipped = stress.TurnRecord(
        session="s1",
        turn=38,
        route="rules",
        context_tokens=200,
        prompt_tokens=0,
        completion_tokens=0,
        total_tokens=0,
        retrieved_chunk_count=0,
        latency_ms=10.0,
        cache_hit=False,
        error="",
        standalone_question="and for minors?",
        message="and for minors?",
        earlier_topic_keywords=("customer", "age"),
        expected_route="data",
        is_late_followup=True,
        router_failed=True,
    )
    assert stress.evaluate_late_followup(skipped) == "SKIPPED"

    # 2) standalone_question identical to raw message -> FAIL
    unchanged = stress.TurnRecord(
        session="s1",
        turn=38,
        route="data",
        context_tokens=200,
        prompt_tokens=100,
        completion_tokens=20,
        total_tokens=120,
        retrieved_chunk_count=0,
        latency_ms=10.0,
        cache_hit=False,
        error="",
        standalone_question="and for minors?",
        message="and for minors?",
        earlier_topic_keywords=("customer", "age"),
        expected_route="data",
        is_late_followup=True,
        router_failed=False,
    )
    assert stress.evaluate_late_followup(unchanged) == "FAIL"

    # 3) Differs from raw message, but does NOT name earlier topic -> FAIL
    missing_topic = stress.TurnRecord(
        session="s1",
        turn=38,
        route="data",
        context_tokens=200,
        prompt_tokens=100,
        completion_tokens=20,
        total_tokens=120,
        retrieved_chunk_count=0,
        latency_ms=10.0,
        cache_hit=False,
        error="",
        standalone_question="What about minor accounts?",
        message="and for minors?",
        earlier_topic_keywords=("wire", "originator"),
        expected_route="data",
        is_late_followup=True,
        router_failed=False,
    )
    assert stress.evaluate_late_followup(missing_topic) == "FAIL"

    # 4) 'sort that by age' routed to 'rules' instead of 'data' -> FAIL
    wrong_route = stress.TurnRecord(
        session="s1",
        turn=37,
        route="rules",
        context_tokens=200,
        prompt_tokens=100,
        completion_tokens=20,
        total_tokens=120,
        retrieved_chunk_count=0,
        latency_ms=10.0,
        cache_hit=False,
        error="",
        standalone_question="List customers with their date of birth and age sorted by age",
        message="sort that by age",
        earlier_topic_keywords=("customer", "birth", "dob"),
        expected_route="data",
        is_late_followup=True,
        router_failed=False,
    )
    assert stress.evaluate_late_followup(wrong_route) == "FAIL"

    # 5) Valid rewrite + earlier topic + 'data' route -> PASS
    valid_sort = stress.TurnRecord(
        session="s1",
        turn=37,
        route="data",
        context_tokens=200,
        prompt_tokens=100,
        completion_tokens=20,
        total_tokens=120,
        retrieved_chunk_count=0,
        latency_ms=10.0,
        cache_hit=False,
        error="",
        standalone_question="List customers with their date of birth and age sorted by age",
        message="sort that by age",
        earlier_topic_keywords=("customer", "birth", "dob"),
        expected_route="data",
        is_late_followup=True,
        router_failed=False,
    )
    assert stress.evaluate_late_followup(valid_sort) == "PASS"


def test_token_breakdown_logged_per_call_and_summarized_on_mock(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Mock run logs per-LLM-call call_type & 6 prompt-part token counts, writes CSV, and prints summary table."""
    report_path = tmp_path / "report_mock.csv"
    records, out_path = stress.run_stress(
        provider="mock",
        turns_a=5,
        scenarios={"a"},
        report_path=report_path,
    )

    assert len(records) == 5
    all_calls = [c for r in records for c in r.call_records]
    call_types = {c.call_type for c in all_calls}
    assert {"router", "answer", "sql", "explain"}.issubset(call_types)

    for call in all_calls:
        parts_sum = (
            call.system_instructions_tokens
            + call.few_shot_examples_tokens
            + call.schema_tokens
            + call.retrieved_chunks_tokens
            + call.history_tokens
            + call.user_message_tokens
        )
        assert call.total_tokens == parts_sum
        assert call.system_instructions_tokens > 0
        assert call.user_message_tokens > 0

    router_calls = [c for c in all_calls if c.call_type == "router"]
    assert any(c.schema_tokens > 0 and c.few_shot_examples_tokens > 0 for c in router_calls)
    assert any(c.history_tokens > 0 for c in router_calls[1:])

    sql_calls = [c for c in all_calls if c.call_type == "sql"]
    assert all(c.schema_tokens > 0 and c.few_shot_examples_tokens > 0 for c in sql_calls)

    answer_calls = [c for c in all_calls if c.call_type == "answer"]
    assert all(c.retrieved_chunks_tokens > 0 for c in answer_calls)

    breakdown_csv = out_path.with_name("token_breakdown_mock.csv")
    assert breakdown_csv.exists()
    with breakdown_csv.open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == len(all_calls)
    assert {
        "session",
        "turn",
        "call_type",
        "system_instructions",
        "few_shot_examples",
        "schema",
        "retrieved_chunks",
        "history",
        "user_message",
        "total_tokens",
    }.issubset(rows[0].keys())

    summary = stress.print_summary(records, out_path)
    out = capsys.readouterr().out
    assert "Token Breakdown (Avg Tokens per Call Type & Prompt Part)" in out
    assert "Average tokens per prompt part (across all LLM calls):" in out
    for ct in ("router", "answer", "sql", "explain"):
        assert ct in summary["avg_tokens_by_call_type"]
        assert ct in out


def test_run_stress_stops_and_reports_daily_limit_reached_on_over_60s_429(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """When a 429 asks to wait >60s, run_stress stops immediately and reports 'daily limit reached'."""
    monkeypatch.setattr(stress, "load_dotenv", lambda *a, **kw: None)
    monkeypatch.setattr("config.load_dotenv", lambda *a, **kw: None)
    monkeypatch.setenv("GROQ_API_KEY", "gsk_daily")
    monkeypatch.setenv("LLM_MODEL", "groq-model")
    monkeypatch.setattr(llm_client.time, "sleep", lambda s: None)

    class _Daily429Resp:
        status_code = 429
        text = '{"error": {"message": "Rate limit reached. Please try again in 180s."}}'
        headers: dict[str, str] = {}

    calls = {"n": 0}

    def fake_post(*args: object, **kwargs: object) -> _Daily429Resp:
        calls["n"] += 1
        return _Daily429Resp()

    monkeypatch.setattr(llm_client.httpx, "post", fake_post)

    report_path = tmp_path / "daily_limit.csv"
    records, out_path = stress.run_stress(
        provider="groq",
        turns_a=5,
        scenarios={"a"},
        report_path=report_path,
    )

    assert len(records) == 1
    assert calls["n"] == 1
    assert records[0].reason == "daily_limit_reached"
    assert records[0].error == "daily limit reached"

    summary = stress.print_summary(records, out_path)
    out = capsys.readouterr().out
    assert summary["daily_limit_reached"] is True
    assert "daily limit reached" in out

