"""Tests for RULES_MODE=notebook_orchestrator: the fixed order of steps and the two agents."""

from collections.abc import Callable
import json
from pathlib import Path
from typing import Any

import pytest

from chat import agent, notebook_answerer, notebook_orchestrator, orchestrator
from chat.hybrid import run_hybrid
from chat.notebook_answerer import NOT_FOUND_SENTENCE, NotebookError
from chat.notebook_orchestrator import (
    ANSWER_PROMPT,
    DATA_AGENT_PROMPT,
    RULES_AGENT_PROMPT,
    orchestrator_rules_answer,
    run_orchestrator,
)
from chat.wiki_answerer import get_rules_answer
from config import Config

QUOTES = {
    "[1]": (
        "However, the bank shall carry out periodic updation at least once in every two years for high-risk "
        "customers, once in every eight years for medium risk customers and once in every 10 years for "
        "low-risk customers from the date of opening of the account / last KYC updation."
    ),
    "[2]": (
        "Notwithstanding the provisions given above, in respect of an individual customer who is categorised "
        "as low-risk, the bank shall allow all transactions and ensure the updation of KYC within one year of "
        "its falling due for KYC or up to June 30, 2026, whichever is later."
    ),
    "[3]": (
        "The bank shall put in place a system of periodic review of risk categorisation of accounts, with "
        "such periodicity being at least once in every six months, and shall establish the need for applying "
        "enhanced due diligence measures."
    ),
}
NORMAL = "Update KYC every two years for high-risk and every 10 years for low-risk customers [1]."
EXTRA = "Low-risk individuals may update KYC within one year of its falling due [2]."
RULE = {"para_path": "42(1)", "statement": "KYC is updated every 10 years for low-risk customers."}
EXTRA_RULE = {"para_path": "42(2)", "statement": "Low-risk individuals get one year of extra time."}
ASK = {"question": "How often must a bank update KYC?"}
ASK_AGAIN = {"question": "Every how many years must KYC be updated?"}


def _config() -> Config:
    return Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="gemini-test",
        db_path=Path("data/nl2sql.db"),
        max_rows=100,
        query_timeout_seconds=10,
        cache_enabled=False,
        rules_mode="notebook_orchestrator",
        notebook_id="nb-123",
    )


def _count(where: str) -> dict[str, Any]:
    return {"sql": f"SELECT COUNT(*) AS n FROM customer WHERE {where}", "assumptions": ["a"], "missing_data": []}


OVERDUE = _count("RISK_CATEGORY = 'L' AND LAST_KYC_UPDATE_DATE <= date('now', '-10 years')")


@pytest.fixture
def play(monkeypatch: pytest.MonkeyPatch) -> Callable[..., list[tuple[str, str]]]:
    """Play back replies for each agent and the notebook, and record every call in order."""

    def install(
        rules: list[Any] = (), data: list[Any] = (), answers: list[Any] = (), notebook: list[str] = ()
    ) -> list[tuple[str, str]]:
        queues = {
            RULES_AGENT_PROMPT: ("rules", list(rules)),
            DATA_AGENT_PROMPT: ("data", list(data)),
            ANSWER_PROMPT: ("answer", list(answers)),
        }
        notes = list(notebook)
        calls: list[tuple[str, str]] = []

        def fake_generate(system_prompt: str, user_prompt: str, **kwargs: Any) -> str:
            name, queue = queues[system_prompt]
            calls.append((name, user_prompt))
            return json.dumps(queue.pop(0))

        def fake_ask(prompt: str, config: Config) -> str:
            calls.append(("notebook", prompt))
            text = notes.pop(0)
            refs = [
                {"citation_number": int(mark[1]), "cited_text": quote}
                for mark, quote in QUOTES.items()
                if mark in text
            ]
            return json.dumps({"answer": text, "references": refs})

        monkeypatch.setattr(agent, "generate", fake_generate)
        monkeypatch.setattr(notebook_answerer, "ask_notebook_mcp", fake_ask)
        return calls

    return install


def _names(calls: list[tuple[str, str]]) -> list[str]:
    return [name for name, _ in calls]


def test_rule_comes_first_then_sql_then_the_explanation(play: Any) -> None:
    calls = play([ASK, {"rules": [RULE]}], [OVERDUE], [{"data_answer": "Low-risk customers are overdue."}], [NORMAL])
    res = run_hybrid("How many low-risk customers are overdue?", config=_config())
    assert _names(calls) == ["rules", "notebook", "rules", "data", "answer"]
    assert "every 10 years" in calls[3][1]  # The data agent gets the rule.
    assert (res.coverage, res.reason, res.error) == ("full", "ok", None)
    assert [c["para_path"] for c in res.citations] == ["42(1)"]
    assert len(res.dataframe) == 1
    assert [(s["agent"], s["action"]) for s in res.steps] == [
        ("Rules agent", "ask_notebook"),
        ("Rules agent", "pick_rules"),
        ("Orchestrator", "get_schema"),
        ("Data agent", "run_sql"),
        ("Data agent", "finish"),
    ]


def test_rules_question_shows_the_notebook_answer_without_the_ai_model(play: Any) -> None:
    calls = play(notebook=[NORMAL])
    res = get_rules_answer("How often is KYC updated?", config=_config())
    assert _names(calls) == ["notebook"]
    assert calls[0][1] == notebook_answerer.NOTEBOOK_PROMPT_TEMPLATE.replace(
        "{question}", "How often is KYC updated?"
    )
    assert (res["coverage"], res["supported"]) == ("full", True)
    assert [c["para_path"] for c in res["citations"]] == ["42(1)"]
    assert "[Para 42(1), p. 42]" in res["answer"]


def test_unknown_limit_sends_the_question_back_to_the_rules_agent(play: Any) -> None:
    guess = _count("LAST_KYC_UPDATE_DATE <= date('now', '-1 year') AND LAST_KYC_UPDATE_DATE > date('now', '-2 years')")
    right = _count("LAST_KYC_UPDATE_DATE <= date('now', '-10 years') AND LAST_KYC_UPDATE_DATE > date('now', '-11 years')")
    calls = play(
        [ASK, {"rules": [EXTRA_RULE]}, ASK, {"rules": [RULE, EXTRA_RULE]}],
        [guess, right],
        [{"data_answer": "They are within the extra time."}],
        [EXTRA, NORMAL],
    )
    res = run_orchestrator("Which low-risk customers are still in the extra time?", True, _config())
    assert _names(calls) == ["rules", "notebook", "rules", "data", "rules", "notebook", "rules", "data", "answer"]
    assert "does not state the time limit 2 years" in calls[4][1]
    assert "'-11 years'" in res.sql
    assert [c["para_path"] for c in res.citations] == ["42(1)", "42(2)"]
    assert [s["status"] for s in res.steps].count("sent_back") == 1


def test_table_that_cannot_check_the_rule_gives_no_numbers(play: Any) -> None:
    no_sql = {"sql": None, "assumptions": [], "missing_data": ["No review date."]}
    calls = play([ASK, {"rules": [RULE]}], [no_sql, {**no_sql, "assumptions": ["All customers."]}], [], [NORMAL])
    res = run_orchestrator("Do we review often enough?", True, _config())
    assert _names(calls) == ["rules", "notebook", "rules", "data", "data"]
    assert "no \"assumptions\"" in calls[4][1]
    assert res.assumptions == ["All customers."]
    assert (res.sql, res.coverage, res.missing_data) == (None, "partial", ["No review date."])
    assert res.steps[-1]["action"] == "no_sql"


def test_missing_normal_limit_is_asked_before_any_sql(play: Any) -> None:
    due = {"para_path": "42(2)", "statement": "Update KYC within one year of its falling due for low-risk individuals."}
    right = _count("LAST_KYC_UPDATE_DATE <= date('now', '-10 years') AND LAST_KYC_UPDATE_DATE > date('now', '-11 years')")
    said = [{"data_answer": "They are within the extra time."}]
    calls = play([ASK, {"rules": [due]}, ASK_AGAIN, {"rules": [RULE, due]}], [right], said, [EXTRA, NORMAL])
    res = run_orchestrator("Which low-risk customers are still in the extra time?", True, _config())
    assert _names(calls) == ["rules", "notebook", "rules", "rules", "notebook", "rules", "data", "answer"]
    assert "how the due date is set" in calls[3][1]
    assert [c["para_path"] for c in res.citations] == ["42(1)", "42(2)"]

    # If the agent never gives the normal limit, its last rules are still used.
    calls = play([ASK, {"rules": [due]}, {"rules": [due]}], [_count("RISK_CATEGORY = 'L'")], said, [EXTRA])
    assert run_orchestrator("Who is late?", True, _config()).citations[0]["para_path"] == "42(2)"


def test_question_about_counting_customers_is_reworded_before_it_is_sent(play: Any) -> None:
    counting = {"question": "What does the KYC updation rule say about the percentage of customers that can be overdue?"}
    calls = play([counting, ASK, {"rules": [RULE]}], [OVERDUE], [{"data_answer": "Some are overdue."}], [NORMAL])
    res = run_orchestrator("What percentage of customers are overdue?", True, _config())
    assert _names(calls) == ["rules", "rules", "notebook", "rules", "data", "answer"]
    assert "Leave out \"percentage of\"" in calls[1][1]
    assert (res.coverage, res.steps[0]["status"]) == ("full", "sent_back")


def test_part_of_a_listed_paragraph_counts_as_that_paragraph(play: Any) -> None:
    review = {"para_path": "41(1)", "statement": "Review the risk category at least once in every six months."}
    no_sql = {"sql": None, "assumptions": ["All customers."], "missing_data": ["No review date."]}
    invented = {"rules": [{"para_path": "42(1)", "statement": "Review once a year."}]}
    calls = play([invented, ASK, {"rules": [review]}], [no_sql], [], ["Review it once in every six months [3]."])
    res = run_orchestrator("Do we review the risk category often enough?", True, _config())
    assert _names(calls) == ["rules", "rules", "notebook", "rules", "data"]
    assert "cannot give rules before the notebook has answered" in calls[0][1]
    assert [c["para_path"] for c in res.citations] == ["41"]
    assert (res.coverage, res.missing_data) == ("partial", ["No review date."])


def test_extra_time_never_reaches_the_data_agent_unless_the_user_asks(play: Any) -> None:
    due = {"para_path": "42(2)", "statement": "Update KYC within one year of its falling due or up to June 30, 2026."}
    said = [{"data_answer": "Low-risk seniors are overdue."}]
    calls = play([ASK, {"rules": [RULE, due]}], [OVERDUE], said, [f"{NORMAL} {EXTRA}"])
    res = run_orchestrator("How many low-risk seniors are overdue for KYC updation?", True, _config())
    data_prompt = calls[3][1]
    assert "every 10 years" in data_prompt
    assert "one year of its falling due" not in data_prompt
    assert [c["para_path"] for c in res.citations] == ["42(1)"]
    assert res.assumptions[-1] == notebook_orchestrator.EXTRA_TIME_LEFT_OUT


def test_percentage_of_customers_never_becomes_a_percentage_limit(play: Any) -> None:
    first = {"question": "What percentage limit applies to medium-risk customers for periodic KYC updation?"}
    second = {"question": "What percentage limit applies for periodic KYC updation?"}
    calls = play([first, second, ASK, {"rules": [RULE]}], [OVERDUE], [{"data_answer": "Some."}], [NORMAL])
    res = run_orchestrator("What percentage of our customers are overdue for KYC updation?", True, _config())
    assert _names(calls) == ["rules", "rules", "rules", "notebook", "rules", "data", "answer"]
    assert "How often must a bank do this?" in calls[2][1]
    assert res.coverage == "full"


def test_kyc_update_date_is_not_used_for_another_kind_of_check(play: Any) -> None:
    review = {"para_path": "41(1)", "statement": "Review the risk categorisation at least once in every six months."}
    guess = _count("LAST_KYC_UPDATE_DATE >= date('now', '-6 months')")
    no_sql = {"sql": None, "assumptions": ["All customers."], "missing_data": ["No risk review date."]}
    answer = "Review it once in every six months [3]."
    calls = play([ASK, {"rules": [review]}], [guess, no_sql], [], [answer])
    res = run_orchestrator("Are we reviewing the risk category as often as RBI requires?", True, _config())
    assert _names(calls) == ["rules", "notebook", "rules", "data", "data"]
    assert "shows only when KYC was updated" in calls[4][1]
    assert (res.sql, res.coverage, res.missing_data) == (None, "partial", ["No risk review date."])


def test_whichever_is_later_is_never_turned_around(play: Any) -> None:
    due = {
        "para_path": "42(2)",
        "statement": "Update KYC within one year of its falling due or up to June 30, 2026, whichever is later.",
    }
    past = "RISK_CATEGORY = 'L' AND date('now') > date(LAST_KYC_UPDATE_DATE, '+10 years') AND date('now') <= "
    year = "date(LAST_KYC_UPDATE_DATE, '+11 years')"
    wrong = _count(f"{past} CASE WHEN {year} < '2026-06-30' THEN {year} ELSE '2026-06-30' END")
    right = _count(f"{past} MAX({year}, '2026-06-30')")
    said = [{"data_answer": "They are within the extra time."}]
    calls = play([ASK, {"rules": [RULE, due]}], [wrong, right], said, [f"{NORMAL} {EXTRA}"])
    res = run_orchestrator("How many low-risk customers are still in the extra time?", True, _config())
    assert "whichever is later" in calls[4][1] and "MAX(first_date" in calls[4][1]
    assert "MAX(" in res.sql
    assert res.dataframe.iloc[0, 0] > 0


def test_named_paragraphs_count_only_if_their_text_fits(play: Any) -> None:
    answer = (
        "Under Paragraph 38 and Paragraph 5(1)(v), for opening an account of a non-individual Legal Person, banks "
        "must identify beneficial owners (BOs) and verify their identity using reliable, independent sources. "
        "Thresholds (Paragraph 5(1)(iv)): natural persons holding more than 10 percent of shares, capital or profits."
    )
    owner = {"para_path": "38", "statement": "Identify the beneficial owner and verify their identity."}
    no_sql = {"sql": None, "assumptions": ["Non-individuals."], "missing_data": ["Beneficial owner details."]}
    calls = play([ASK, {"rules": [owner]}], [no_sql], [], [answer])
    res = run_orchestrator("Check beneficial ownership compliance of our customers.", True, _config())
    listed = calls[2][1].split("Paragraphs you may cite: ")[1].split("\n")[0]
    assert "38 (" in listed and "5(1)(iv) (" in listed
    assert "5(1)(v)" not in listed
    assert [c["para_path"] for c in res.citations] == ["38"]


def test_same_question_is_not_sent_to_the_notebook_twice(play: Any) -> None:
    said = [{"data_answer": "Some are overdue."}]
    calls = play([ASK, ASK, ASK_AGAIN, {"rules": [RULE]}], [OVERDUE], said, [NOT_FOUND_SENTENCE, NORMAL])
    res = run_orchestrator("Who is overdue for KYC updation?", True, _config())
    assert _names(calls) == ["rules", "notebook", "rules", "rules", "notebook", "rules", "data", "answer"]
    assert "already asked exactly this" in calls[3][1]
    assert res.coverage == "full"


def test_no_rule_means_no_sql(play: Any) -> None:
    calls = play([ASK, {"rules": []}, ASK_AGAIN], notebook=[NOT_FOUND_SENTENCE, NOT_FOUND_SENTENCE])
    res = run_orchestrator("How many customers have a credit score below 600?", True, _config())
    assert _names(calls) == ["rules", "notebook", "rules", "rules", "notebook"]
    assert (res.coverage, res.reason, res.sql) == ("none", "rule_not_found", None)
    assert "credit score" in res.missing_data[0]


def test_unsafe_sql_is_corrected_and_repeated_guesses_are_never_run(play: Any) -> None:
    good = [{"data_answer": "Done."}]
    play([ASK, {"rules": [RULE]}], [{"sql": "DELETE FROM customer"}, OVERDUE], good, [NORMAL])
    res = run_orchestrator("Who is overdue?", True, _config())
    assert [s["status"] for s in res.steps] == ["ok", "ok", "ok", "sent_back", "ok", "ok"]
    assert res.coverage == "full"

    guess = _count("LAST_KYC_UPDATE_DATE <= date('now', '-5 years')")
    play([ASK, {"rules": [RULE]}, {"rules": [RULE]}] + [{"rules": [RULE]}] * 3, [guess] * 4, [], [NORMAL])
    res = run_orchestrator("Who is overdue?", True, _config())
    assert (res.sql, res.coverage) == (None, "partial")
    assert "No SQL passed the checks" in res.missing_data[0]


def test_invented_numbers_are_never_shown(play: Any) -> None:
    wrong = {"data_answer": "987654 customers are overdue."}
    play([ASK, {"rules": [RULE]}], [OVERDUE], [wrong, wrong], [NORMAL])
    res = run_orchestrator("How many are overdue?", True, _config())
    assert "987654" not in res.answer
    assert "Its result is in the table" in res.answer


def test_customer_names_never_reach_the_notebook(play: Any) -> None:
    calls = play([ASK, {"rules": [RULE]}], notebook=[NORMAL])
    res = orchestrator_rules_answer("How often must UC000001 update KYC?", _config())
    assert res["coverage"] == "full"
    sent = [prompt for name, prompt in calls if name == "notebook"]
    assert len(sent) == 1 and "UC000001" not in sent[0]


@pytest.mark.parametrize("needs_data", [True, False])
def test_failures_are_error_answers(play: Any, monkeypatch: pytest.MonkeyPatch, needs_data: bool) -> None:
    play([ASK])

    def fail(prompt: str, config: Config) -> str:
        raise NotebookError("rate_limited", "RATE_LIMITED: daily limit")

    monkeypatch.setattr(notebook_answerer, "ask_notebook_mcp", fail)
    res = run_orchestrator("Q", needs_data, _config())
    assert (res.coverage, res.reason) == ("error", "rate_limited")

    play([{"rules": "x"}] * notebook_orchestrator.MAX_RULE_TURNS)
    if needs_data:
        assert run_orchestrator("Q", True, _config()).coverage in ("none", "error")


def test_chat_shows_who_did_each_step(play: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    play(notebook=[NORMAL])
    monkeypatch.setattr(
        orchestrator, "route_question", lambda *a, **k: {"route": "rules", "standalone_question": "Q"}
    )
    res = orchestrator.handle("orchestrator-rules", "Q", config=_config())
    assert res.coverage == "full"
    assert res.to_dict()["steps"][0]["agent"] == "Orchestrator"
    assert res.can_save_to_wiki is False
