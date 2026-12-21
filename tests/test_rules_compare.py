"""Mock-LLM unit tests for eval/run_rules_compare.py."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import sys
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import Config
from eval.run_rules_compare import (
    load_chunk_para_paths,
    load_questions,
    normalize_expected_para_to_chunk,
    normalize_expected_paras,
    normalize_para,
    para_prefix_matches,
    parse_modes,
    run_comparison,
    score_para_recall_precision,
    score_unanswerable,
)


def _test_config() -> Config:
    return Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="gemini-test",
        db_path=Path("data/nl2sql.db"),
        max_rows=100,
        query_timeout_seconds=10,
        rules_mode="rag",
        wiki_top_k=2,
    )


def test_para_normalization_and_prefix_matching() -> None:
    assert normalize_para("Para 44(1)") == "44(1)"
    assert normalize_para("[para 42(3)(ii)]") == "42(3)(ii)"
    assert normalize_para("44") == "44"

    assert para_prefix_matches("44", "44(1)") is True
    assert para_prefix_matches("Para 44", "Para 44(2)") is True
    assert para_prefix_matches("42(1)", "42(1)") is True
    assert para_prefix_matches("4", "44(1)") is False
    assert para_prefix_matches("44(1)", "44(2)") is False


def test_recall_and_precision_maths() -> None:
    # Prefix match: expected "44" matches cited "44(1)", "44(2)"; "99" is extra.
    recall, precision = score_para_recall_precision(
        expected_paras=["Para 44", "Para 28(1)"],
        cited_paras=["44(1)", "44(2)", "99"],
    )
    assert recall == pytest.approx(0.5)
    assert precision == pytest.approx(2 / 3)

    # Full match
    r_full, p_full = score_para_recall_precision(["42(1)"], ["Para 42(1)"])
    assert r_full == 1.0
    assert p_full == 1.0

    # No citations on answerable question
    r_zero, p_zero = score_para_recall_precision(["42(1)"], [])
    assert r_zero == 0.0
    assert p_zero == 0.0

    # Unanswerable (no expected paras)
    assert score_para_recall_precision([], ["42(1)"]) == (None, None)


def test_unanswerable_scoring() -> None:
    assert score_unanswerable(True, "full", "Any answer") is None
    assert score_unanswerable(False, "none", "Anything") is True
    assert (
        score_unanswerable(False, "partial", "The Directions do not specify a minimum CIBIL score.")
        is True
    )
    assert (
        score_unanswerable(False, "full", "The minimum CIBIL score is 750 [Para 99, p. 1].")
        is False
    )


def test_parse_modes_and_load_questions_filters(tmp_path: Path) -> None:
    assert parse_modes("rag,wiki") == ["rag", "wiki"]
    assert parse_modes("wiki, wiki_rag, wiki") == ["wiki", "wiki_rag"]
    with pytest.raises(ValueError, match="Unsupported mode"):
        parse_modes("rag,unknown")

    q_path = tmp_path / "qs.json"
    q_path.write_text(
        json.dumps(
            [
                {"id": 1, "question": "Q1", "expected_paras": ["42(1)"], "answerable": True},
                {"id": 5, "question": "Q5", "expected_paras": ["65(2)"], "answerable": True},
                {"id": 9, "question": "Q9", "expected_paras": ["28(1)"], "answerable": True},
            ]
        ),
        encoding="utf-8",
    )
    assert [q["id"] for q in load_questions(q_path, ids=[1, 9])] == [1, 9]
    assert [q["id"] for q in load_questions(q_path, limit=2)] == [1, 5]


def test_budget_stops_cleanly_with_partial_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import llm.client as llm_client_mod

    questions = [
        {"id": 1, "question": "Q1", "expected_paras": ["42(1)"], "answerable": True},
        {"id": 2, "question": "Q2", "expected_paras": ["28(1)"], "answerable": True},
        {"id": 3, "question": "Q3", "expected_paras": ["65(2)"], "answerable": True},
    ]

    live_counter = 0

    def fake_orig_generate(
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        config: Any = None,
        *args: Any,
        **kwargs: Any,
    ) -> str:
        nonlocal live_counter
        live_counter += 1
        return json.dumps(
            {
                "answer": "Answer [Para 42(1), p. 42].",
                "cited_paras": ["42(1)"],
                "coverage": "full",
            }
        )

    def fake_get_rules_answer(question: str, sub_questions: Any = None, config: Any = None) -> dict[str, Any]:
        # Call the patched llm.client.generate so budget/cache tracker intercepts it.
        reply = llm_client_mod.generate(
            system_prompt=f"sys-{config.rules_mode}",
            user_prompt=f"user-{question}",
            config=config,
        )
        parsed = json.loads(reply)
        return {
            "answer": parsed["answer"],
            "parts": [],
            "citations": [{"para_path": "42(1)", "pages": "42"}],
            "unverified_citations": [],
            "related_sections": [],
            "coverage": parsed["coverage"],
            "supported": True,
            "reason": "ok",
            "chunks_used": [],
            "wiki_pages": ["topics/periodic-kyc-updation.md"] if config.rules_mode == "wiki" else [],
        }

    monkeypatch.setattr("llm.client.generate", fake_orig_generate)
    monkeypatch.setattr("eval.run_rules_compare.get_rules_answer", fake_get_rules_answer)

    report_path = tmp_path / "report.md"
    csv_path = tmp_path / "out.csv"
    res = run_comparison(
        questions=questions,
        modes=["rag", "wiki"],
        config=_test_config(),
        report_path=report_path,
        csv_path=csv_path,
        budget=2,
    )

    assert res["partial"] is True
    assert res["live_calls"] == 2
    assert live_counter == 2
    assert len(res["rows"]) == 2
    assert report_path.is_file()
    assert "PARTIAL REPORT" in report_path.read_text(encoding="utf-8")
    assert csv_path.is_file()


def test_modes_filter_disagreements_and_cache_hits_make_no_live_calls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import llm.client as llm_client_mod

    questions = [
        {"id": 1, "question": "Periodic KYC?", "expected_paras": ["42(1)"], "answerable": True},
        {"id": 2, "question": "Min CIBIL score?", "expected_paras": [], "answerable": False},
    ]

    live_counter = 0

    def fake_orig_generate(
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        config: Any = None,
        *args: Any,
        **kwargs: Any,
    ) -> str:
        nonlocal live_counter
        live_counter += 1
        if "CIBIL" in user_prompt:
            return json.dumps(
                {"answer": "The Directions do not specify this.", "cited_paras": [], "coverage": "none"}
            )
        if config.rules_mode == "wiki":
            return json.dumps(
                {
                    "answer": "Wiki says 2/8/10 years [Para 42(1), p. 42].",
                    "cited_paras": ["42(1)"],
                    "coverage": "full",
                }
            )
        # RAG misses Para 42(1) to trigger a >= 0.5 recall disagreement.
        return json.dumps(
            {
                "answer": "RAG cited wrong para [Para 16, p. 21].",
                "cited_paras": ["16"],
                "coverage": "full",
            }
        )

    def fake_get_rules_answer(question: str, sub_questions: Any = None, config: Any = None) -> dict[str, Any]:
        reply = llm_client_mod.generate(
            system_prompt=f"sys-{config.rules_mode}",
            user_prompt=f"user-{question}",
            config=config,
        )
        parsed = json.loads(reply)
        cites = [{"para_path": p, "pages": "42"} for p in parsed["cited_paras"]]
        return {
            "answer": parsed["answer"],
            "parts": [],
            "citations": cites,
            "unverified_citations": ["999"] if config.rules_mode == "rag" and cites else [],
            "related_sections": [],
            "coverage": parsed["coverage"],
            "supported": parsed["coverage"] != "none",
            "reason": "ok",
            "chunks_used": [],
            "wiki_pages": ["topics/periodic-kyc-updation.md"] if config.rules_mode == "wiki" else [],
        }

    monkeypatch.setattr("llm.client.generate", fake_orig_generate)
    monkeypatch.setattr("eval.run_rules_compare.get_rules_answer", fake_get_rules_answer)

    cache_path = tmp_path / "llm_cache.sqlite"
    report_path = tmp_path / "report.md"
    csv_path = tmp_path / "out.csv"

    # First run: populates cache (2 questions x 2 modes = 4 live calls).
    res1 = run_comparison(
        questions=questions,
        modes=["rag", "wiki"],
        config=_test_config(),
        report_path=report_path,
        csv_path=csv_path,
        llm_cache_path=cache_path,
    )
    assert res1["live_calls"] == 4
    assert res1["cache_hits"] == 0
    assert live_counter == 4

    report_text = report_path.read_text(encoding="utf-8")
    assert "## Disagreements (Recall Delta >= 0.5)" in report_text
    assert "### Q1 (recall delta: 1.00)" in report_text
    assert "Wiki says 2/8/10 years" in report_text

    with csv_path.open("r", encoding="utf-8") as fh:
        csv_rows = list(csv.DictReader(fh))
    assert len(csv_rows) == 4
    wiki_q1 = next(r for r in csv_rows if r["id"] == "1" and r["mode"] == "wiki")
    assert wiki_q1["wiki_pages"] == "topics/periodic-kyc-updation.md"

    # Second run with same cache: 0 live calls, 4 cache hits!
    res2 = run_comparison(
        questions=questions,
        modes=["rag", "wiki"],
        config=_test_config(),
        report_path=report_path,
        csv_path=csv_path,
        llm_cache_path=cache_path,
    )
    assert res2["live_calls"] == 0
    assert res2["cache_hits"] == 4
    assert live_counter == 4  # unchanged

    # Modes filter: wiki only -> 2 rows, all mode == "wiki"
    res3 = run_comparison(
        questions=questions,
        modes=["wiki"],
        config=_test_config(),
        report_path=report_path,
        csv_path=csv_path,
        llm_cache_path=cache_path,
    )
    assert len(res3["rows"]) == 2
    assert all(r["mode"] == "wiki" for r in res3["rows"])
    assert res3["live_calls"] == 0
    assert res3["cache_hits"] == 2


def test_expected_para_chunk_normalization_and_q2_scoring() -> None:
    chunk_paras = {"5(2)(v)", "21", "42", "42(3)", "42(3)(v)"}

    # 21(2) and 21(5) both normalise to 21 and de-duplicate when only Para 21 exists.
    assert normalize_expected_para_to_chunk("21(2)", chunk_paras) == "21"
    assert normalize_expected_para_to_chunk("21(5)", chunk_paras) == "21"
    assert normalize_expected_paras(["21(2)", "21(5)"], chunk_paras) == ["21"]

    # Existing finer chunk is kept (not collapsed to parent).
    assert normalize_expected_para_to_chunk("42(3)(v)", chunk_paras) == "42(3)(v)"

    # Q2 example: expected ["5(2)(v)", "21(2)", "21(5)"], cited ["21"] -> recall 0.5, precision 1.0
    norm_q2 = normalize_expected_paras(["5(2)(v)", "21(2)", "21(5)"], chunk_paras)
    assert norm_q2 == ["5(2)(v)", "21"]
    recall, precision = score_para_recall_precision(
        expected_paras=["5(2)(v)", "21(2)", "21(5)"],
        cited_paras=["Para 21"],
        valid_chunk_paras=chunk_paras,
    )
    assert recall == pytest.approx(0.5)
    assert precision == pytest.approx(1.0)

    # Also verify against the real repo chunks.jsonl for Q2.
    real_chunk_paras = load_chunk_para_paths()
    assert normalize_expected_paras(["5(2)(v)", "21(2)", "21(5)"], real_chunk_paras) == [
        "5(2)(v)",
        "21",
    ]
    assert normalize_expected_para_to_chunk("42(3)(v)", real_chunk_paras) == "42(3)(v)"


def test_rescore_skips_uncached_and_shows_original_and_normalized_expected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import llm.client as llm_client_mod

    questions = [
        {
            "id": 2,
            "question": "Walk-in customer CDD threshold?",
            "expected_paras": ["5(2)(v)", "21(2)", "21(5)"],
            "answerable": True,
        },
        {
            "id": 99,
            "question": "Uncached question?",
            "expected_paras": ["42(1)"],
            "answerable": True,
        },
    ]

    live_counter = 0

    def fake_orig_generate(
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        config: Any = None,
        *args: Any,
        **kwargs: Any,
    ) -> str:
        nonlocal live_counter
        live_counter += 1
        return json.dumps(
            {
                "answer": "Threshold is Rs 50,000 [Para 21, p. 24].",
                "cited_paras": ["21"],
                "coverage": "full",
            }
        )

    def fake_get_rules_answer(question: str, sub_questions: Any = None, config: Any = None) -> dict[str, Any]:
        reply = llm_client_mod.generate(
            system_prompt=f"sys-{config.rules_mode}",
            user_prompt=f"user-{question}",
            config=config,
        )
        parsed = json.loads(reply)
        cites = [{"para_path": p, "pages": "24"} for p in parsed["cited_paras"]]
        return {
            "answer": parsed["answer"],
            "parts": [],
            "citations": cites,
            "unverified_citations": [],
            "related_sections": [],
            "coverage": parsed["coverage"],
            "supported": True,
            "reason": "ok",
            "chunks_used": [],
            "wiki_pages": ["topics/customer-identification-procedure.md"]
            if config.rules_mode == "wiki"
            else [],
        }

    monkeypatch.setattr("llm.client.generate", fake_orig_generate)
    monkeypatch.setattr("eval.run_rules_compare.get_rules_answer", fake_get_rules_answer)

    cache_path = tmp_path / "llm_cache.sqlite"
    report_path = tmp_path / "report.md"
    csv_path = tmp_path / "out.csv"

    # Seed cache with only Q2 in wiki mode (1 live call).
    run_comparison(
        questions=[questions[0]],
        modes=["wiki"],
        config=_test_config(),
        report_path=report_path,
        csv_path=csv_path,
        llm_cache_path=cache_path,
    )
    assert live_counter == 1

    # Now --rescore across Q2 + Q99: Q2 is scored from cache (0.5 recall, 1.0 prec), Q99 skipped, 0 live calls.
    res = run_comparison(
        questions=questions,
        modes=["wiki"],
        config=_test_config(),
        report_path=report_path,
        csv_path=csv_path,
        llm_cache_path=cache_path,
        rescore=True,
    )
    assert live_counter == 1  # zero new live calls!
    assert res["live_calls"] == 0
    assert res["cache_hits"] == 1
    assert res["skipped_uncached"] == 1
    assert len(res["rows"]) == 1
    row = res["rows"][0]
    assert row["id"] == 2
    assert row["expected_paras"] == ["5(2)(v)", "21(2)", "21(5)"]
    assert row["normalized_expected_paras"] == ["5(2)(v)", "21"]
    assert row["para_recall"] == pytest.approx(0.5)
    assert row["para_precision"] == pytest.approx(1.0)

    report_text = report_path.read_text(encoding="utf-8")
    assert "5(2)(v), 21(2), 21(5)" in report_text
    assert "5(2)(v), 21" in report_text
    assert "`--rescore`" in report_text
