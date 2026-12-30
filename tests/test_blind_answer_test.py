"""Checks the 20 new questions against the RBI text, and the blind marking steps (no real AI calls)."""

import json
from pathlib import Path

import pytest

from eval import blind_answer_test as bat


def test_every_needed_fact_comes_from_the_rbi_text() -> None:
    texts: dict[str, str] = {}
    for line in Path("data/circular/chunks.jsonl").read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        texts[rec["para_path"]] = texts.get(rec["para_path"], "") + " " + " ".join(rec["text"].split())

    questions = json.loads(bat.QUESTIONS_PATH.read_text(encoding="utf-8"))
    assert [q["id"] for q in questions] == list(range(1, 21))
    assert sum(q["answerable"] for q in questions) == 18
    for q in questions:
        assert q["required_facts"]
        assert list(q["source_quotes"]) == q["expected_paras"]
        for para, quote in q["source_quotes"].items():
            assert quote in texts[para], f"Question {q['id']}: quote not found in Para {para}"


def _fake_rows(questions, modes, broken=None):
    return [
        {
            "id": q["id"],
            "mode": mode,
            "coverage": "error" if (q["id"], mode) == broken else "full",
            "answer": f"written by {mode} [Para 45, p. 47]",
        }
        for q in questions
        for mode in modes
    ]


@pytest.fixture
def fake_run(tmp_path, monkeypatch):
    seen = {}

    def fake_comparison(**kwargs):
        seen.update(kwargs)
        return {"rows": _fake_rows(kwargs["questions"], kwargs["modes"], seen.get("broken"))}

    monkeypatch.setattr(bat, "RESULT_DIR", tmp_path)
    monkeypatch.setattr(bat, "run_comparison", fake_comparison)
    return seen


def test_run_mark_and_score(fake_run, tmp_path, capsys) -> None:
    assert bat.run_test(budget=70, delay=0) == 0
    assert fake_run["config"].notebook_focused is False
    marks_path = tmp_path / "marks.json"

    shown: list[str] = []

    def marker(_: str) -> str:
        shown.append(capsys.readouterr().out)
        if len(shown) == 5:
            return "q"
        return "r" if "written by notebook" in shown[-1] else "w"

    assert bat.mark_answers(marks_path, ask=marker) == 0
    assert bat.score_marks(marks_path) == 1  # Not finished, so no result is shown.
    assert "Right" not in capsys.readouterr().out
    assert bat.mark_answers(marks_path, ask=marker) == 0
    assert len(shown) == 61  # 60 answers, and the one that was shown again after the stop.
    assert "[Para" not in "".join(shown)

    capsys.readouterr()
    assert bat.score_marks(marks_path) == 0
    out = capsys.readouterr().out
    assert "| notebook | 20 | 0 | 0 |" in out
    assert "| wiki | 0 | 0 | 20 |" in out
    assert "notebook is clearly ahead, by 20 right answers." in out


def test_small_lead_is_a_tie(fake_run, tmp_path, capsys) -> None:
    bat.run_test(budget=70, delay=0)
    marks = {}
    for qid in range(1, 21):
        order = bat.blind_order(qid)
        wrong = {"rag"} | ({"wiki"} if qid <= 2 else set())
        marks[str(qid)] = {str(n): "w" if m in wrong else "r" for n, m in enumerate(order, 1)}
    path = tmp_path / "marks.json"
    path.write_text(json.dumps(marks), encoding="utf-8")
    assert bat.score_marks(path) == 0
    assert "No clear winner: the lead is 2" in capsys.readouterr().out


def test_failed_answers_are_never_marked(fake_run, tmp_path, capsys) -> None:
    fake_run["broken"] = (3, "wiki")
    assert bat.run_test(budget=70, delay=0) == 1
    assert "Only 59 of 60" in capsys.readouterr().out
    assert not (tmp_path / "answers.json").exists()


def test_order_is_mixed_but_stable() -> None:
    orders = [tuple(bat.blind_order(i)) for i in range(1, 21)]
    assert orders == [tuple(bat.blind_order(i)) for i in range(1, 21)]
    assert {o[0] for o in orders} == set(bat.MODES)
