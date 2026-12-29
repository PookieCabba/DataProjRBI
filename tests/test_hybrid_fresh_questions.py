"""Checks the answer keys of the two unseen question sets (rule + data questions F01-F06 and G01-G06)."""

import json
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from chat.hybrid import HybridResult
from eval import run_hybrid_eval
from pipeline.validator import validate_sql

DB_PATH = Path("data/nl2sql.db")
FRESH_PATH = Path("eval/hybrid_fresh_questions.json")
FINAL_PATH = Path("eval/hybrid_final_questions.json")


@pytest.mark.parametrize(("path", "letter"), [(FRESH_PATH, "F"), (FINAL_PATH, "G")])
def test_unseen_questions_have_working_answer_keys(path: Path, letter: str) -> None:
    items = run_hybrid_eval.load_hybrid_questions(path)
    assert [item["id"] for item in items] == [f"{letter}0{n}" for n in range(1, 7)]

    chunk_lines = Path("data/circular/chunks.jsonl").read_text(encoding="utf-8").splitlines()
    paras = {json.loads(line)["para_path"] for line in chunk_lines}

    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    try:
        for item in items:
            assert item["expected_para"] in paras
            sql = item["gold_sql"]
            if sql is None:
                assert item["expect_missing_data"] is True
                continue
            ok, error = validate_sql(sql, allowed_tables={"customer"})
            assert ok, f"{item['id']} failed validator: {error}"
            perfect = HybridResult(
                standalone_question=item["question"],
                answer="ok",
                coverage="full",
                reason="ok",
                rules=[{"para_path": item["expected_para"], "statement": "rule"}],
                assumptions=["assumption"],
                sql=sql,
                dataframe=pd.read_sql_query(sql, con),
            )
            assert not perfect.dataframe.empty
            assert run_hybrid_eval.evaluate_hybrid_question(item, perfect, con)["passed"]
    finally:
        con.close()
