"""Pytest suite for db.seed, db.schema, and customer_data_dictionary.csv (Step 2D-0)."""

from datetime import date
from pathlib import Path
import sqlite3

import pandas as pd

from db.schema import DEFAULT_DICTIONARY_PATH, get_schema_text
from db.seed import seed_database


def test_data_dictionary_includes_risk_and_kyc_columns() -> None:
    """data/customer_data_dictionary.csv defines RISK_CATEGORY and LAST_KYC_UPDATE_DATE."""
    df = pd.read_csv(DEFAULT_DICTIONARY_PATH)
    by_col = {str(row["COLUMN_NAME"]).strip(): row for _, row in df.iterrows()}

    assert "RISK_CATEGORY" in by_col
    risk = by_col["RISK_CATEGORY"]
    assert str(risk["DATA_TYPE"]).strip() == "TEXT"
    assert str(risk["DESCRIPTION"]).strip() != ""
    enum_vals = {line.strip() for line in str(risk["ENUMERATION"]).splitlines() if line.strip()}
    assert enum_vals == {"L", "M", "H"}

    assert "LAST_KYC_UPDATE_DATE" in by_col
    kyc = by_col["LAST_KYC_UPDATE_DATE"]
    assert "DATE" in str(kyc["DATA_TYPE"]).upper()
    assert str(kyc["DESCRIPTION"]).strip() != ""
    assert str(kyc["ENUMERATION"]).strip() != ""


def test_seed_database_deterministic_rerunnable_and_consistent(tmp_path: Path) -> None:
    """seed_database is deterministic, re-runnable, and satisfies all column consistency rules."""
    db_path = tmp_path / "test_customer.db"

    n1 = seed_database(db_path)
    assert n1 == 1000
    with sqlite3.connect(db_path) as con:
        df1 = pd.read_sql_query("SELECT * FROM customer ORDER BY UCIC", con)

    # Re-runnable and deterministic on a second invocation.
    n2 = seed_database(db_path)
    assert n2 == 1000
    with sqlite3.connect(db_path) as con:
        df2 = pd.read_sql_query("SELECT * FROM customer ORDER BY UCIC", con)

    assert df1.equals(df2)

    expected_cols = {
        "UCIC",
        "CUSTOMER_NAME",
        "CUST_GENDER",
        "DOB_DOI",
        "MINOR_FLAG",
        "SENIOR_CITIZEN_FLAG",
        "MOBILE_NUMBER",
        "COM_AREA_PINCODE",
        "CUSTOMER_CREATION_DATE",
        "RISK_CATEGORY",
        "LAST_KYC_UPDATE_DATE",
    }
    assert set(df1.columns) == expected_cols

    # Existing consistency rules preserved.
    non_ind = df1[df1["CUST_GENDER"] == "O"]
    ind = df1[df1["CUST_GENDER"] != "O"]
    assert (non_ind["MINOR_FLAG"] == "NA").all()
    assert (non_ind["SENIOR_CITIZEN_FLAG"] == "NA").all()
    assert (df1["CUSTOMER_CREATION_DATE"] >= df1["DOB_DOI"]).all()

    # RISK_CATEGORY rules: values in {L, M, H}, mostly L > M > H, non-individuals higher M/H share.
    assert set(df1["RISK_CATEGORY"].unique()) == {"L", "M", "H"}
    counts = df1["RISK_CATEGORY"].value_counts()
    assert counts["L"] > counts["M"] > counts["H"] > 0

    ind_mh_rate = ind["RISK_CATEGORY"].isin(["M", "H"]).mean()
    non_ind_mh_rate = non_ind["RISK_CATEGORY"].isin(["M", "H"]).mean()
    assert non_ind_mh_rate > ind_mh_rate

    # LAST_KYC_UPDATE_DATE rules: valid ISO date, between creation date and today, ~25% equal to creation date.
    today_iso = date.today().isoformat()
    parsed = pd.to_datetime(df1["LAST_KYC_UPDATE_DATE"], format="%Y-%m-%d", errors="raise")
    assert len(parsed) == 1000
    assert (df1["LAST_KYC_UPDATE_DATE"] >= df1["CUSTOMER_CREATION_DATE"]).all()
    assert (df1["LAST_KYC_UPDATE_DATE"] <= today_iso).all()

    never_updated_rate = (df1["LAST_KYC_UPDATE_DATE"] == df1["CUSTOMER_CREATION_DATE"]).mean()
    assert 0.15 <= never_updated_rate <= 0.35


def test_schema_text_includes_risk_and_last_kyc_update_date(tmp_path: Path) -> None:
    """get_schema_text exposes RISK_CATEGORY and LAST_KYC_UPDATE_DATE with metadata."""
    db_path = tmp_path / "schema_check.db"
    seed_database(db_path)

    schema_text = get_schema_text(db_path)
    assert "RISK_CATEGORY (TEXT):" in schema_text
    assert "Allowed values: L; M; H" in schema_text
    assert "LAST_KYC_UPDATE_DATE (TEXT, stored as ISO YYYY-MM-DD):" in schema_text
    assert "Format: ISO YYYY-MM-DD" in schema_text

