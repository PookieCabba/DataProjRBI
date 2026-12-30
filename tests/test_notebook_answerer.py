"""Tests for RULES_MODE=notebook: the NotebookLM call, quote matching, and the compare run."""

from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path
import sys
from typing import Any

import pytest

from chat import notebook_answerer
from chat.notebook_answerer import (
    NOT_FOUND_SENTENCE,
    NotebookError,
    ask_notebook,
    cite_paragraphs,
    match_paragraphs,
    notebook_answer,
)
from chat.wiki_answerer import get_rules_answer
from config import Config, load_config
from eval.run_rules_compare import run_comparison

# Copied from a real NotebookLM reply on 2026-12-24: it drops the (1), (2), (3) labels.
SMALL_ACCOUNT_QUOTE = (
    "28. Notwithstanding anything contained in paragraph 23 and as an alternative thereto,\n"
    "in case an individual who desires to open a bank account, the bank shall open a ‘Small\n"
    "Account’, which entails the following limitations:the aggregate of all credits in a "
    "financial year does not exceed Rupees One Lakh;the aggregate of all withdrawals and "
    "transfers in a month does not exceed ₹10,000;\nandthe balance at any point of time does "
    "not exceed ₹50,000.Provided that the bank shall not consider this limit on balance when "
    "making deposits\nthrough Government grants, welfare benefits and payment against procurements."
)


def _config(**changes: Any) -> Config:
    base = Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="gemini-test",
        db_path=Path("data/nl2sql.db"),
        max_rows=100,
        query_timeout_seconds=10,
        rules_mode="notebook",
        notebook_id="nb-123",
    )
    return replace(base, **changes)


def _reply(answer: str, *quotes: str) -> str:
    refs = [{"citation_number": i, "cited_text": q} for i, q in enumerate(quotes, start=1)]
    return json.dumps({"answer": answer, "references": refs})


def _fake_tool(tmp_path: Path, body: str) -> str:
    """Write a small executable that stands in for the notebooklm command."""
    script = tmp_path / "fake_tool.py"
    script.write_text(f"import json, os, sys\n{body}\n", encoding="utf-8")
    tool = tmp_path / "notebooklm"
    # Go through sh: a "#!" line cannot hold a Python path that has spaces in it.
    tool.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8")
    tool.chmod(0o755)
    return str(tool)


def test_ask_notebook_uses_our_notebook_fresh_chat_and_hides_api_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "secret")
    tool = _fake_tool(
        tmp_path,
        "print(json.dumps({'answer': 'ok', 'args': sys.argv[1:], "
        "'prompt': sys.stdin.read(), 'env': sorted(os.environ)}))",
    )
    seen = json.loads(ask_notebook("--what is KYC?", _config(notebooklm_bin=tool)))
    assert seen["args"] == [
        "ask", "--notebook", "nb-123", "--new", "--json", "--prompt-file", "-",
    ]
    assert seen["prompt"] == "--what is KYC?"
    assert "GROQ_API_KEY" not in seen["env"]


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("print(json.dumps({'error': True, 'code': 'RATE_LIMITED', 'message': 'x'})); sys.exit(1)", "rate_limited"),
        ("print(json.dumps({'error': True, 'code': 'AUTH_REQUIRED', 'message': 'x'})); sys.exit(1)", "config_error"),
        ("print(json.dumps({'answer': '  '}))", "empty_response"),
        ("sys.stderr.write('boom'); sys.exit(1)", "llm_error"),
    ],
)
def test_ask_notebook_reports_each_failure(tmp_path: Path, body: str, reason: str) -> None:
    with pytest.raises(NotebookError) as caught:
        ask_notebook("Q", _config(notebooklm_bin=_fake_tool(tmp_path, body)))
    assert caught.value.reason == reason


def test_ask_notebook_needs_an_id_and_an_installed_tool() -> None:
    for cfg in (_config(notebook_id=""), _config(notebooklm_bin="/nonexistent/notebooklm")):
        with pytest.raises(NotebookError) as caught:
            ask_notebook("Q", cfg)
        assert caught.value.reason == "config_error"


def test_real_quote_maps_to_exactly_its_three_paragraphs() -> None:
    assert [p["para_path"] for p in match_paragraphs(SMALL_ACCOUNT_QUOTE)] == [
        "28(1)", "28(2)", "28(3)",
    ]


def test_similar_wording_elsewhere_is_not_matched() -> None:
    # Para 25(4) uses almost the same words as Para 28(1).
    quote = "the aggregate of all credits in a financial year does not exceed Rupees One Lakh;"
    assert [p["para_path"] for p in match_paragraphs(quote)] == ["28(1)"]


def test_unknown_or_tiny_quotes_match_nothing() -> None:
    assert match_paragraphs("The minimum credit score for a home loan is 750 points.") == []
    assert match_paragraphs("bank") == []


def test_a_paragraph_cut_off_by_the_quote_is_still_found() -> None:
    # Para 42(3)(v) starts here, but the quote ends in the middle of it.
    text = next(
        p["body_text"]
        for p in notebook_answerer._load_para_index("data/circular/chunks.jsonl")
        if p["para_path"] == "42(3)(v)"
    )
    quote = SMALL_ACCOUNT_QUOTE + text[: len(text) // 3]
    assert [p["para_path"] for p in match_paragraphs(quote)] == [
        "28(1)", "28(2)", "28(3)", "42(3)(v)",
    ]


def test_each_sentence_cites_only_the_paragraphs_that_fit_it() -> None:
    raw = (
        "* **Balance:** the balance cannot exceed ₹50,000 [1].\n"
        "* Credits in a financial year cannot exceed One Lakh [1][1] [9].\n\n---\n💡 I can also help."
    )
    text, cited = cite_paragraphs(raw, "", {1: match_paragraphs(SMALL_ACCOUNT_QUOTE)})
    assert text == (
        "- Balance: the balance cannot exceed ₹50,000 [Para 28(3), p. 36].\n"
        "- Credits in a financial year cannot exceed One Lakh [Para 28(1), p. 36]."
    )
    assert [p["para_path"] for p in cited] == ["28(3)", "28(1)"]


def test_notebook_answer_returns_verified_citations(monkeypatch: pytest.MonkeyPatch) -> None:
    prompts: list[str] = []

    def fake_ask(prompt: str, config: Config) -> str:
        prompts.append(prompt)
        return _reply("The balance cap is ₹50,000 [1].", SMALL_ACCOUNT_QUOTE)

    monkeypatch.setattr(notebook_answerer, "ask_notebook", fake_ask)
    res = get_rules_answer("What is the balance cap?", config=_config())
    assert prompts[0].endswith("Question: What is the balance cap?")
    assert res["coverage"] == "full"
    assert [c["para_path"] for c in res["citations"]] == ["28(3)"]
    assert res["unverified_citations"] == []
    assert res["chunks_used"][0]["text"].startswith("28. Notwithstanding")


def test_focused_wording_is_added_only_when_switched_on(monkeypatch: pytest.MonkeyPatch) -> None:
    prompts: list[str] = []

    def fake_ask(prompt: str, config: Config) -> str:
        prompts.append(prompt)
        return _reply("The balance cap is ₹50,000 [1].", SMALL_ACCOUNT_QUOTE)

    monkeypatch.setattr(notebook_answerer, "ask_notebook", fake_ask)
    notebook_answer("Q", config=_config())
    notebook_answer("Q", config=_config(notebook_focused=True))
    notebook_answer("Q", config=_config(notebook_focused=True), allow_general_rule=True)
    note = notebook_answerer.FOCUS_NOTE
    assert prompts[0] == notebook_answerer.NOTEBOOK_PROMPT_TEMPLATE.replace("{question}", "Q")
    assert [prompt.count(note) for prompt in prompts] == [0, 1, 1]
    assert prompts[1].replace(note, "") == prompts[0]
    assert notebook_answerer.GENERAL_RULE_NOTE in prompts[2]


def test_config_reads_the_focused_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("LLM_MODEL", "gemini-test")
    monkeypatch.setenv("GEMINI_API_KEY", "dummy")
    monkeypatch.setenv("NOTEBOOK_FOCUSED", "true")
    assert load_config().notebook_focused is True
    monkeypatch.setenv("NOTEBOOK_FOCUSED", "false")
    assert load_config().notebook_focused is False


@pytest.mark.parametrize(
    ("answer", "quotes", "coverage", "reason"),
    [
        (NOT_FOUND_SENTENCE, (), "none", "llm_says_none"),
        ("The score is 750 [1].", ("Some text that is not in the RBI Directions at all.",), "none", "no_verified_citation"),
        (f"The cap is ₹50,000 [1]. {NOT_FOUND_SENTENCE}", (SMALL_ACCOUNT_QUOTE,), "partial", "ok"),
    ],
)
def test_coverage_follows_the_verified_quotes(
    monkeypatch: pytest.MonkeyPatch,
    answer: str,
    quotes: tuple[str, ...],
    coverage: str,
    reason: str,
) -> None:
    monkeypatch.setattr(notebook_answerer, "ask_notebook", lambda p, c: _reply(answer, *quotes))
    res = notebook_answer("Q", config=_config())
    assert (res["coverage"], res["reason"]) == (coverage, reason)


def test_failed_call_becomes_an_error_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(prompt: str, config: Config) -> str:
        raise NotebookError("rate_limited", "RATE_LIMITED: daily limit")

    monkeypatch.setattr(notebook_answerer, "ask_notebook", fail)
    res = notebook_answer("Q", config=_config())
    assert (res["coverage"], res["reason"], res["citations"]) == ("error", "rate_limited", [])


def test_config_needs_a_notebook_id(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("LLM_MODEL", "gemini-test")
    monkeypatch.setenv("GEMINI_API_KEY", "dummy")
    monkeypatch.setenv("RULES_MODE", "notebook")
    monkeypatch.setenv("NOTEBOOK_ID", "")
    with pytest.raises(ValueError, match="NOTEBOOK_ID"):
        load_config(env_path=Path("/nonexistent/.env"))
    monkeypatch.setenv("NOTEBOOK_ID", "nb-123")
    assert load_config(env_path=Path("/nonexistent/.env")).notebook_id == "nb-123"


def _compare(tmp_path: Path, count: int) -> dict[str, Any]:
    questions = [
        {"id": i, "question": f"Q{i}", "expected_paras": ["28(1)"], "answerable": True}
        for i in range(1, count + 1)
    ]
    return run_comparison(
        questions=questions,
        modes=["notebook"],
        config=_config(rules_mode="rag"),
        report_path=tmp_path / "report.md",
        csv_path=tmp_path / "out.csv",
        budget=45,
        llm_cache_path=tmp_path / "cache.sqlite",
    )


def test_compare_run_caches_replies_and_stops_at_the_daily_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    def limited(prompt: str, config: Config) -> str:
        calls.append(prompt)
        if len(calls) == 3:
            raise NotebookError("rate_limited", "RATE_LIMITED: daily limit")
        return _reply("Credits in a financial year are capped at One Lakh [1].", SMALL_ACCOUNT_QUOTE)

    monkeypatch.setattr(notebook_answerer, "ask_notebook", limited)
    first = _compare(tmp_path, count=4)
    assert first["partial"] is True
    assert [r["id"] for r in first["rows"]] == [1, 2]  # The failed question is not scored.
    assert "NotebookLM stopped answering" in (tmp_path / "report.md").read_text(encoding="utf-8")

    second = _compare(tmp_path, count=4)
    assert (second["live_calls"], second["cache_hits"], second["partial"]) == (2, 2, False)
    assert second["summaries"][0]["avg_recall"] == 1.0
    assert "| n/a |" in (tmp_path / "report.md").read_text(encoding="utf-8")
