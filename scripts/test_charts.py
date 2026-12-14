"""Test script for pipeline.charts with 3 hand-made DataFrames."""

from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.charts import build_figure, suggest_chart


def main() -> None:
    """Test suggest_chart and build_figure on category counts, time series, and a single value."""
    cases = [
        (
            "Break down customer counts by gender.",
            pd.DataFrame(
                {
                    "CUST_GENDER": ["F", "M", "O", "T"],
                    "customer_count": [437, 431, 107, 25],
                }
            ),
        ),
        (
            "How many customers were created each year?",
            pd.DataFrame(
                {
                    "creation_year": ["2020", "2021", "2022", "2023", "2024", "2025"],
                    "customer_count": [52, 61, 58, 70, 64, 75],
                }
            ),
        ),
        (
            "How many customers are there in total?",
            pd.DataFrame({"total_customers": [1000]}),
        ),
    ]

    for idx, (question, df) in enumerate(cases, start=1):
        spec = suggest_chart(question, df)
        fig = build_figure(spec, df)
        print(f"[{idx}] Q: {question}")
        print(f"    Spec: {spec}")
        print(f"    Figure built: {fig is not None} ({type(fig).__name__})\n")


if __name__ == "__main__":
    main()

