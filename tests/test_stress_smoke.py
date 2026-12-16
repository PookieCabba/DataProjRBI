"""Smoke test for eval/stress/run_stress.py on scenario (a) with 10 mock turns."""

from pathlib import Path

import pytest

from chat import sessions
from chat.context import CONTEXT_MAX_TOKENS
from eval.stress.run_stress import run_stress


@pytest.fixture(autouse=True)
def _clean_sessions() -> None:
    sessions.clear_all()
    yield
    sessions.clear_all()


def test_stress_scenario_a_10_turns_within_context_budget(tmp_path: Path) -> None:
    """Scenario (a) with 10 turns on mock LLM never exceeds CONTEXT_MAX_TOKENS (700)."""
    report_path = tmp_path / "stress_smoke.csv"
    records, out_path = run_stress(
        provider="mock",
        turns_a=10,
        scenarios={"a"},
        report_path=report_path,
    )

    assert out_path.exists()
    assert len(records) == 10
    assert all(r.error == "" for r in records)
    assert all(r.context_tokens <= CONTEXT_MAX_TOKENS for r in records)
    assert any(r.context_tokens > 0 for r in records[1:])
    assert {r.route for r in records} >= {"rules", "data", "smalltalk", "out_of_scope"}

