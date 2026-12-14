"""Test script for pipeline.explainer using a hand-made DataFrame."""

from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.explainer import explain


def main() -> None:
    """Run explain() on an empty DataFrame and a hand-made DataFrame."""
    empty_df = pd.DataFrame(columns=["CUST_GENDER", "customer_count"])
    print("Empty DataFrame explanation:")
    print(explain("How many customers by gender?", "SELECT ...", empty_df))
    print()

    sample_df = pd.DataFrame(
        {
            "CUST_GENDER": ["F", "M", "O", "T"],
            "customer_count": [437, 431, 107, 25],
        }
    )
    question = "Break down customer counts by gender."
    sql = (
        "SELECT CUST_GENDER, COUNT(*) AS customer_count "
        "FROM customer GROUP BY CUST_GENDER ORDER BY customer_count DESC"
    )
    print("Sample DataFrame explanation:")
    print(explain(question, sql, sample_df))


if __name__ == "__main__":
    main()

