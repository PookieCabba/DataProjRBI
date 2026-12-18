"""Verification script for the database layer (Step 2)."""

import pandas as pd
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from config import load_config
from db.connection import get_readonly_connection
from db.schema import get_schema_text


def main() -> None:
    """Print sample rows, row count, flag distributions, and schema text."""
    cfg = load_config()

    with get_readonly_connection(cfg.db_path) as conn:
        df = pd.read_sql_query("SELECT * FROM customer", conn)

        print(f"Row count: {len(df)}\n")
        print("First 5 rows:")
        print(df.head(5).to_string(index=False))
        print()

        for col in ("CUST_GENDER", "MINOR_FLAG", "SENIOR_CITIZEN_FLAG", "RISK_CATEGORY"):
            print(f"Value counts for {col}:")
            print(df[col].value_counts(dropna=False).to_string())
            print()

        segment = df["CUST_GENDER"].apply(
            lambda g: "Non-individual (O)" if g == "O" else "Individual (M/F/T)"
        )
        print("RISK_CATEGORY by segment:")
        print(pd.crosstab(segment, df["RISK_CATEGORY"], margins=True).to_string())
        print()

        never_updated = int((df["LAST_KYC_UPDATE_DATE"] == df["CUSTOMER_CREATION_DATE"]).sum())
        print(
            f"LAST_KYC_UPDATE_DATE: min={df['LAST_KYC_UPDATE_DATE'].min()}, "
            f"max={df['LAST_KYC_UPDATE_DATE'].max()}, "
            f"never_updated={never_updated}/{len(df)} ({100.0 * never_updated / len(df):.1f}%)\n"
        )

        try:
            conn.execute(text("DELETE FROM customer WHERE UCIC = 'UC000001'"))
            raise AssertionError("Expected read-only connection to reject DELETE")
        except OperationalError as exc:
            print(f"Read-only check passed: {exc}\n")

    print("Schema text:")
    print(get_schema_text(cfg.db_path))


if __name__ == "__main__":
    main()

