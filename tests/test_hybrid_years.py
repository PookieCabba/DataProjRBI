"""A year in the user's question must reach the data check, or no count is shown."""

import json

import pandas as pd
import pytest

from chat import hybrid
from config import load_config
from pipeline import explainer
from pipeline.run import Result

QUESTION = "How many medium-risk customers have a KYC due date in 2031?"
WRONG = "How many customers with RISK_CATEGORY M have LAST_KYC_UPDATE_DATE more than 8 years before today?"
RIGHT = "How many customers with RISK_CATEGORY M have a due date (LAST_KYC_UPDATE_DATE plus 8 years) in 2031?"


def _reply(data_question: str) -> str:
    rule = {"para_path": "42(1)", "statement": "Every 8 years.", "parameters": {"years": 8}}
    return json.dumps({"coverage": "full", "rules": [rule], "data_question": data_question})


@pytest.fixture
def run(monkeypatch):
    chunk = {"para_path": "42(1)", "pages": "42", "text": "Every 8 years for medium risk."}
    found = {"coverage": "full", "chunks_used": [chunk], "retrieved": [chunk]}
    monkeypatch.setattr(hybrid, "retrieve_wiki_context", lambda **kwargs: found)
    monkeypatch.setattr(hybrid, "retrieve_excerpts", lambda **kwargs: found)
    monkeypatch.setenv("RULES_MODE", "wiki_rag")
    asked: list[str] = []

    def fake_data(question, config=None):
        asked.append(question)
        return Result(question=question, sql="SELECT 7", dataframe=pd.DataFrame({"n": [7]}), explanation="Seven.", chart_spec={}, figure=None)

    monkeypatch.setattr(hybrid, "answer_question", fake_data)

    def _run(*data_questions: str):
        replies = [_reply(q) for q in data_questions]
        prompts: list[str] = []

        def fake_generate(**kwargs):
            prompts.append(kwargs["user_prompt"])
            return replies.pop(0)

        monkeypatch.setattr(hybrid, "generate", fake_generate)
        return hybrid.run_hybrid(QUESTION, config=load_config()), asked, prompts

    return _run


def test_a_dropped_year_is_asked_again(run):
    result, asked, prompts = run(WRONG, RIGHT)
    assert asked == [RIGHT]
    assert len(prompts) == 2 and "2031" in prompts[1].split("Validation feedback")[1]
    assert result.coverage == "full"


def test_no_count_is_shown_when_the_year_stays_missing(run):
    result, asked, _ = run(WRONG, WRONG)
    assert asked == []
    assert result.sql is None
    assert result.coverage == "partial"
    assert "2031" in result.missing_data[-1]


def test_a_correct_year_needs_no_second_call(run):
    _, asked, prompts = run(RIGHT)
    assert asked == [RIGHT]
    assert len(prompts) == 1


@pytest.mark.parametrize(
    ("question", "years"),
    [
        ("Who is due in 2027 or 2028?", ["2027", "2028"]),
        ("Under the KYC Directions, 2025, who is overdue?", []),
        ("Under the KYC Directions 2025, who is overdue?", []),
        ("Who deposited Rs 2000?", []),
        ("Who is overdue by 10 years?", []),
    ],
)
def test_which_numbers_count_as_years(question, years):
    assert hybrid.find_missing_years(question, "How many customers?") == years


def test_explanations_have_no_stars(monkeypatch):
    monkeypatch.setattr(explainer, "generate", lambda **kwargs: "There are **736 customers**.")
    text = explainer.explain("q", "SELECT 1", pd.DataFrame({"n": [736]}), config=load_config())
    assert text == "There are 736 customers."
