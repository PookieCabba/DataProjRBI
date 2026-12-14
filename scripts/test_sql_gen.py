"""Test script for NL-to-SQL generation across 8 varied sample questions."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import load_config
from db.schema import get_schema_text
from pipeline.sql_generator import generate_sql

SAMPLE_QUESTIONS: tuple[str, ...] = (
    "How many customers are there in total?",
    "Break down customer counts by gender.",
    "Which 5 pincodes have the most senior citizens and super-senior citizens?",
    "How many customers joined each year since 2020?",
    "List 10 minor customers along with their date of birth and pincode.",
    "How many non-individual customers are there, and what is the oldest incorporation date?",
    "How many customers have a mobile number starting with 9?",
    "What is the total loan balance for each customer?",
)


def main() -> None:
    """Generate SQL for 8 sample questions and print each result without executing."""
    cfg = load_config()
    schema_text = get_schema_text(cfg.db_path)

    for idx, question in enumerate(SAMPLE_QUESTIONS, start=1):
        sql = generate_sql(question=question, schema_text=schema_text, config=cfg)
        print(f"[{idx}] Q: {question}")
        print(f"    SQL: {sql}\n")


if __name__ == "__main__":
    main()

