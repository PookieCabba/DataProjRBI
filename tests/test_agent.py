"""Tests for RULES_MODE=notebook_agent: the action loop, its limits, and the MCP call."""

from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path
import sys
from typing import Any, Callable

import pytest

from chat import agent, notebook_answerer, orchestrator
from chat.agent import MAX_STEPS, agent_rules_answer, run_agent
from chat.hybrid import run_hybrid
from chat.notebook_answerer import NOT_FOUND_SENTENCE, NotebookError, ask_notebook_mcp, cite_paragraphs
from chat.wiki_answerer import get_rules_answer
from config import Config, load_config
from eval.run_rules_compare import run_comparison
import llm.client as llm_client
from pipeline.executor import execute_sql

SMALL_ACCOUNT_QUOTE = (
    "the aggregate of all credits in a financial year does not exceed Rupees One Lakh;"
    "the aggregate of all withdrawals and transfers in a month does not exceed ₹10,000;\n"
    "andthe balance at any point of time does not exceed ₹50,000."
)
RULE = {"para_path": "28(1)", "statement": "Credits in a year may not exceed One Lakh."}
ASK = {"action": "ask_notebook", "question": "What is the yearly credit cap?"}
SCHEMA = {"action": "get_schema"}
COUNT = {"action": "run_sql", "sql": "SELECT COUNT(*) AS n FROM customer"}


def _config(**changes: Any) -> Config:
    base = Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="gemini-test",
        db_path=Path("data/nl2sql.db"),
        max_rows=100,
        query_timeout_seconds=10,
        cache_enabled=False,
        rules_mode="notebook_agent",
        notebook_id="nb-123",
    )
    return replace(base, **changes)


def _finish(**fields: Any) -> dict[str, Any]:
    return {"action": "finish", **fields}


@pytest.fixture
def script(monkeypatch: pytest.MonkeyPatch) -> Callable[..., dict[str, list[str]]]:
    """Play back model replies and NotebookLM replies, and record what each was sent.

    The last NotebookLM reply repeats when the agent asks more often than there are replies.
    """

    def install(
        *actions: Any, reply: str | list[str] = "Credits are capped at One Lakh [1]."
    ) -> dict[str, list[str]]:
        replies = [reply] if isinstance(reply, str) else list(reply)
        seen: dict[str, list[str]] = {"model": [], "notebook": []}
        queue = [a if isinstance(a, str) else json.dumps(a) for a in actions]

        def fake_generate(system_prompt: str, user_prompt: str, **kwargs: Any) -> str:
            seen["model"].append(user_prompt)
            return queue.pop(0)

        def fake_ask(prompt: str, config: Config) -> str:
            seen["notebook"].append(prompt)
            text = replies.pop(0) if len(replies) > 1 else replies[0]
            refs = [{"citation_number": 1, "cited_text": SMALL_ACCOUNT_QUOTE}] if "[1]" in text else []
            return json.dumps({"answer": text, "references": refs})

        monkeypatch.setattr(agent, "generate", fake_generate)
        monkeypatch.setattr(llm_client, "generate", fake_generate)  # The compare run wraps this one.
        monkeypatch.setattr(notebook_answerer, "ask_notebook_mcp", fake_ask)
        return seen

    return install


def test_rules_question_asks_the_notebook_then_answers_with_its_tags(script: Any) -> None:
    seen = script(ASK, _finish(answer="The cap is One Lakh a year [Para 28(1), p. 36]."))
    res = get_rules_answer("What is the yearly credit cap?", config=_config())
    assert res["coverage"] == "full"
    assert res["citations"] == [{"para_path": "28(1)", "pages": "36"}]
    assert res["chunks_used"][0]["text"]
    assert [s["action"] for s in res["steps"]] == ["ask_notebook", "finish"]
    assert seen["notebook"][0].endswith("Question: What is the yearly credit cap?")
    assert "Paragraphs you may cite: 28(1) (p. 36)" in seen["model"][1]


def test_invented_tags_are_removed(script: Any) -> None:
    script(ASK, _finish(answer="One Lakh [Para 28(1), p. 36]. Also this [Para 99, p. 1]."))
    res = agent_rules_answer("Q", config=_config())
    assert res["answer"] == "One Lakh [Para 28(1), p. 36]. Also this."
    assert [c["para_path"] for c in res["citations"]] == ["28(1)"]


def test_answer_without_tags_is_sent_back_and_then_replaced(script: Any) -> None:
    seen = script(ASK, *[_finish(answer="One Lakh.")] * (MAX_STEPS - 1))
    res = agent_rules_answer("Q", config=_config())
    assert "copied exactly" in seen["model"][2]
    assert "must be finish" in seen["model"][-1]
    assert res["answer"] == "Credits are capped at One Lakh [Para 28(1), p. 36]."


def test_question_that_the_directions_do_not_answer(script: Any) -> None:
    script(ASK, _finish(answer=NOT_FOUND_SENTENCE), reply=NOT_FOUND_SENTENCE)
    res = agent_rules_answer("Q", config=_config())
    assert (res["coverage"], res["answer"], res["citations"]) == ("none", NOT_FOUND_SENTENCE, [])


def test_rule_and_data_question_runs_safe_sql(script: Any) -> None:
    seen = script(
        ASK,
        SCHEMA,
        COUNT,
        _finish(rules=[RULE], data_answer="There are 1,000 customers.", assumptions=["All count."]),
    )
    res = run_hybrid("How many customers?", config=_config())
    assert (res.coverage, res.reason) == ("full", "ok")
    assert res.dataframe.iloc[0, 0] == 1000
    assert res.sql == COUNT["sql"]
    assert res.rules[0]["pages"] == "36"
    assert res.citations[0]["excerpt"]
    assert "**Customer Data Result:**\nThere are 1,000 customers." in res.answer
    assert "Samples:" not in seen["model"][2]
    assert "SENIOR_CITIZEN_FLAG" in seen["model"][2]


def test_unsafe_sql_is_refused_and_the_model_can_correct_it(script: Any) -> None:
    script(
        ASK,
        SCHEMA,
        {"action": "run_sql", "sql": "DELETE FROM customer"},
        {"action": "run_sql", "sql": "SELECT nope FROM customer"},
        COUNT,
        _finish(rules=[RULE], data_answer="There are 1000 customers."),
    )
    res = run_agent("How many customers?", True, _config())
    assert res.coverage == "full"
    assert len(res.attempts) == 2
    assert "SQL refused" in res.steps[2]["outcome"]
    assert [s["status"] for s in res.steps] == ["ok", "ok", "sent_back", "sent_back", "ok", "ok"]
    assert res.steps[1]["outcome"].endswith("…")


def test_steps_out_of_order_are_refused(script: Any) -> None:
    script(COUNT, ASK, COUNT, SCHEMA, COUNT, ASK, _finish(rules=[RULE], data_answer="1000 customers."))
    res = run_agent("How many customers?", True, _config())
    outcomes = [s["outcome"] for s in res.steps]
    assert "no RBI rule was found yet" in outcomes[0]
    assert "read the schema" in outcomes[2]
    assert "after customer data was read" in outcomes[5]
    assert res.coverage == "full"


def test_numbers_that_no_result_shows_are_never_shown(script: Any) -> None:
    bad = _finish(rules=[RULE], data_answer="There are 57 customers.")
    script(ASK, SCHEMA, COUNT, *[bad] * (MAX_STEPS - 3))
    res = run_agent("How many customers?", True, _config())
    assert "no result shows: 57" in res.steps[3]["outcome"]
    assert "57" not in res.answer
    assert res.dataframe.iloc[0, 0] == 1000


def test_customer_details_never_reach_the_notebook(script: Any) -> None:
    name = execute_sql("SELECT CUSTOMER_NAME FROM customer LIMIT 1", config=_config()).iloc[0, 0]
    people = ["UC000002", "9876543210", name]
    seen = script(
        *[{"action": "ask_notebook", "question": f"Is {person} high risk?"} for person in people],
        ASK,
        _finish(answer="One Lakh [Para 28(1), p. 36]."),
    )
    res = agent_rules_answer("Q", config=_config())
    assert all("names a customer" in step["outcome"] for step in res["steps"][:3])
    assert len(seen["notebook"]) == 1
    assert res["coverage"] == "full"


def test_missing_column_is_reported_without_sql(script: Any) -> None:
    script(
        ASK, ASK, SCHEMA, _finish(), _finish(missing_data=["No credit score column."]), reply=NOT_FOUND_SENTENCE
    )
    res = run_agent("How many customers have a low credit score?", True, _config())
    assert "what the table lacks" in res.steps[3]["outcome"]
    assert (res.coverage, res.sql, res.missing_data) == ("none", None, ["No credit score column."])
    assert "No credit score column." in res.answer


def test_data_question_without_a_rule_must_ask_once_more(script: Any) -> None:
    seen = script(
        ASK,
        _finish(missing_data=["No rule."]),
        ASK,
        SCHEMA,
        COUNT,
        _finish(rules=[RULE], data_answer="1000 customers."),
        reply=[NOT_FOUND_SENTENCE, "Credits are capped at One Lakh [1]."],
    )
    res = run_agent("How many customers?", True, _config())
    assert "Ask the notebook once more" in seen["model"][1]
    assert "no RBI rule was found yet" in res.steps[1]["outcome"]
    assert len(seen["notebook"]) == 2
    assert res.coverage == "full"


@pytest.mark.parametrize("para_path", ["28(1) (p. 36)", "Para 28(1) (p. 36)", "28(1), p. 36"])
def test_rule_copied_with_its_page_is_accepted(script: Any, para_path: str) -> None:
    rule = {**RULE, "para_path": para_path}
    script(ASK, SCHEMA, _finish(rules=[rule], assumptions=["a"], missing_data=["No owner records."]))
    res = run_agent("Check it", True, _config())
    assert (res.coverage, len(res.steps)) == ("partial", 3)
    assert [c["para_path"] for c in res.citations] == ["28(1)"]


def test_final_answer_without_an_action_name_is_a_finish(script: Any) -> None:
    script(ASK, SCHEMA, {"rules": [RULE], "data_answer": "", "missing_data": ["No owner records."]})
    res = run_agent("Check it", True, _config())
    assert (res.coverage, res.steps[-1]["action"]) == ("partial", "finish")


def test_time_limit_that_the_rule_does_not_state_is_never_run(script: Any) -> None:
    def count(limit: str) -> dict[str, str]:
        sql = f"SELECT COUNT(*) AS n FROM customer WHERE LAST_KYC_UPDATE_DATE <= date('now', '{limit}')"
        return {"action": "run_sql", "sql": sql}

    reply = "Update KYC every ten years, plus 1 year of extra time [1]."
    done = _finish(rules=[RULE], data_answer="The count is in the table.")
    script(
        ASK, SCHEMA, count("-11 years"), count("-10 years"), count("-11 years"), done, reply=reply
    )
    res = run_agent("Who is overdue?", True, _config())
    assert "does not state the time limit 11 years" in res.steps[2]["outcome"]
    assert [s["status"] for s in res.steps] == ["ok", "ok", "sent_back", "ok", "sent_back", "ok"]
    assert "'-10 years'" in res.sql  # The refused SQL never replaces the good result.
    assert (res.coverage, res.attempts) == ("full", [])

    script(ASK, SCHEMA, count("-10 years', '-1 year"), count("-120 months"), done, reply=reply)
    res = run_agent("Who is overdue?", True, _config())
    assert "10 years + 1 years" in res.steps[2]["outcome"]

    nested = {"action": "run_sql", "sql": "SELECT COUNT(*) AS n FROM customer WHERE date('now') > "
              "date(date(LAST_KYC_UPDATE_DATE, '+10 years'), '+1 year')"}
    script(ASK, SCHEMA, nested, count("-120 months"), done, reply=reply)
    res = run_agent("Who is overdue?", True, _config())
    assert "10 years + 1 years" in res.steps[2]["outcome"]
    assert "'-120 months'" in res.sql


def test_paragraph_and_glossary_numbers_are_not_time_limits(script: Any) -> None:
    reply = "Under Paragraph 42(2), update KYC within one year of its falling due [1]."
    sql = "SELECT COUNT(*) AS n FROM customer WHERE LAST_KYC_UPDATE_DATE <= date('now', '-2 years')"
    guess = {"action": "run_sql", "sql": sql}
    done = _finish(rules=[RULE], missing_data=["The normal time limit."])
    script(ASK, SCHEMA, guess, done, reply=reply)
    res = run_agent("Who is past the due date?", True, _config())
    assert "does not state the time limit 2 years" in res.steps[2]["outcome"]
    assert "ask the notebook for it" in res.steps[2]["outcome"]
    assert (res.sql, res.coverage) == (None, "partial")


@pytest.mark.parametrize("latest", ["'-11 years'", "'-10 years', '-1 year'"])
def test_extra_time_may_be_added_only_when_the_user_asks_about_it(script: Any, latest: str) -> None:
    reply = "Every 10 years, plus one year after falling due [1]."
    sql = f"SELECT COUNT(*) AS n FROM customer WHERE LAST_KYC_UPDATE_DATE > date('now', {latest})"
    query = {"action": "run_sql", "sql": sql}
    done = _finish(rules=[RULE], data_answer="The table shows it.", missing_data=["None checked."])
    for question, status in (("Who is still within the extra time?", "ok"), ("Who is overdue?", "sent_back")):
        script(ASK, SCHEMA, query, done, reply=reply)
        assert run_agent(question, True, _config()).steps[2]["status"] == status


def test_only_data_questions_accept_a_general_rule(script: Any) -> None:
    seen = script(ASK, SCHEMA, COUNT, _finish(rules=[RULE], data_answer="1000 customers."))
    run_agent("Q", True, _config())
    assert notebook_answerer.GENERAL_RULE_NOTE in seen["notebook"][0]
    assert agent.SCHEMA_REMINDER in seen["model"][2]
    seen = script(ASK, _finish(answer="One Lakh [Para 28(1), p. 36]."))
    agent_rules_answer("Q", config=_config())
    assert seen["notebook"] == [
        notebook_answerer.NOTEBOOK_PROMPT_TEMPLATE.replace("{question}", ASK["question"])
    ]


def test_only_data_questions_get_the_rule_question_tip(script: Any) -> None:
    seen = script(ASK, _finish(answer=NOT_FOUND_SENTENCE), reply=NOT_FOUND_SENTENCE)
    agent_rules_answer("Q", config=_config())
    assert len(seen["notebook"]) == 1
    assert not any(agent.RULE_QUESTION_TIP in p or agent.ASK_AGAIN in p for p in seen["model"])
    seen = script(ASK, SCHEMA, COUNT, _finish(rules=[RULE], data_answer="1000 customers."))
    run_agent("Q", True, _config())
    assert all(agent.RULE_QUESTION_TIP in p for p in seen["model"])


def test_rule_that_the_table_cannot_check_is_partial(script: Any) -> None:
    script(ASK, SCHEMA, _finish(rules=[RULE], assumptions=["a"], missing_data=["No owner records."]))
    res = run_agent("Check it", True, _config())
    assert (res.coverage, res.sql) == ("partial", None)
    assert [c["para_path"] for c in res.citations] == ["28(1)"]


def test_unreadable_replies_end_in_an_error(script: Any) -> None:
    script(*["I think so"] * MAX_STEPS)
    res = run_agent("Q", False, _config())
    assert (res.coverage, res.reason, len(res.steps)) == ("error", "llm_error", MAX_STEPS)


def test_notebook_failure_is_an_error_answer(script: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    script(ASK)

    def fail(prompt: str, config: Config) -> str:
        raise NotebookError("rate_limited", "RATE_LIMITED: daily limit")

    monkeypatch.setattr(notebook_answerer, "ask_notebook_mcp", fail)
    res = agent_rules_answer("Q", config=_config())
    assert (res["coverage"], res["reason"]) == ("error", "rate_limited")


@pytest.mark.parametrize("route", ["rules", "both"])
def test_chat_shows_the_agent_steps(script: Any, monkeypatch: pytest.MonkeyPatch, route: str) -> None:
    if route == "rules":
        script(ASK, _finish(answer="One Lakh [Para 28(1), p. 36]."))
    else:
        script(ASK, SCHEMA, COUNT, _finish(rules=[RULE], data_answer="1000 customers."))
    monkeypatch.setattr(
        orchestrator, "route_question", lambda *a, **k: {"route": route, "standalone_question": "Q"}
    )
    res = orchestrator.handle(f"agent-{route}", "Q", config=_config())
    assert res.route == route
    assert res.coverage == "full"
    assert res.steps[0]["action"] == "ask_notebook"
    assert set(res.to_dict()["steps"][0]) == {"action", "input", "outcome", "status"}
    assert res.can_save_to_wiki is False
    assert res.row_count == (1 if route == "both" else 0)


def _fake_environment(tmp_path: Path, body: str) -> str:
    """Make a folder whose ``python`` runs ``body``, like the NotebookLM environment."""
    fake = tmp_path / "fake.py"
    fake.write_text(f"import json, os, sys\n{body}\n", encoding="utf-8")
    python = tmp_path / "python"
    python.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{fake}" "$@"\n', encoding="utf-8")
    python.chmod(0o755)
    return str(tmp_path / "notebooklm")


def test_mcp_call_sends_the_notebook_and_hides_api_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "secret")
    tool = _fake_environment(
        tmp_path,
        "print(json.dumps({'answer': 'ok', 'args': sys.argv[1:], "
        "'sent': json.load(sys.stdin), 'env': sorted(os.environ)}))",
    )
    seen = json.loads(ask_notebook_mcp("What is KYC?", _config(notebooklm_bin=tool)))
    assert seen["sent"] == {"notebook": "nb-123", "question": "What is KYC?"}
    assert seen["args"][0] == "-I"
    assert seen["args"][1].endswith("notebook_mcp_bridge.py")
    assert "GROQ_API_KEY" not in seen["env"]


def test_mcp_errors_keep_their_reason(tmp_path: Path) -> None:
    tool = _fake_environment(
        tmp_path, "print(json.dumps({'error': True, 'code': 'RATE_LIMITED', 'message': 'x'}))"
    )
    with pytest.raises(NotebookError) as caught:
        ask_notebook_mcp("Q", _config(notebooklm_bin=tool))
    assert caught.value.reason == "rate_limited"


def test_closing_offers_are_removed_but_bullets_stay() -> None:
    text, _ = cite_paragraphs("Rule.\n\n- I can also be a bullet\n\n📋 I can also detail more.", "", {})
    assert text == "Rule.\n\n- I can also be a bullet"


@pytest.mark.parametrize("mode", ["notebook_agent", "notebook_orchestrator"])
def test_config_accepts_the_mode_and_needs_a_notebook_id(
    monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    for name, value in {
        "LLM_PROVIDER": "gemini",
        "LLM_MODEL": "gemini-test",
        "GEMINI_API_KEY": "dummy",
        "RULES_MODE": mode,
        "NOTEBOOK_ID": "",
    }.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match="NOTEBOOK_ID"):
        load_config(env_path=Path("/nonexistent/.env"))
    monkeypatch.setenv("NOTEBOOK_ID", "nb-123")
    assert load_config(env_path=Path("/nonexistent/.env")).rules_mode == mode


def test_compare_run_scores_the_agent_and_reuses_saved_replies(
    script: Any, tmp_path: Path
) -> None:
    def compare(mode: str) -> dict[str, Any]:
        return run_comparison(
            questions=[
                {"id": 1, "question": ASK["question"], "expected_paras": ["28(1)"], "answerable": True}
            ],
            modes=[mode],
            config=_config(),
            report_path=tmp_path / "report.md",
            csv_path=tmp_path / "out.csv",
            llm_cache_path=tmp_path / "cache.sqlite",
        )

    script(ASK, _finish(answer="One Lakh [Para 28(1), p. 36]."))
    first = compare("notebook_agent")
    assert (first["live_calls"], first["summaries"][0]["avg_recall"]) == (3, 1.0)
    second = compare("notebook")  # The same question to the same notebook: no new call.
    assert (second["live_calls"], second["cache_hits"]) == (0, 1)
