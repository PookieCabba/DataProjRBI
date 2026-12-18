"""Seed the local SQLite database with synthetic Indian customer data."""

from datetime import date, timedelta
from pathlib import Path
import random

from faker import Faker
import pandas as pd
from sqlalchemy import text

from config import load_config
from db.connection import get_engine

DEFAULT_DICTIONARY_PATH = Path("data/customer_data_dictionary.csv")
ROW_COUNT = 1000
SEED = 42
# Fixed reference date matching the original seeded dataset so re-running seed.py
# preserves all existing rows and gold SQL results deterministically.
SEED_REFERENCE_DATE = date(2026, 12, 10)

# Realistic 6-digit Indian pincodes across major cities.
INDIAN_PINCODES: tuple[str, ...] = (
    "400001", "400051", "400076",  # Mumbai
    "110001", "110016", "110075",  # New Delhi
    "560001", "560034", "560103",  # Bengaluru
    "600001", "600020", "600096",  # Chennai
    "700001", "700029", "700091",  # Kolkata
    "500001", "500032", "500081",  # Hyderabad
    "411001", "411014", "411045",  # Pune
    "380001", "380015", "380054",  # Ahmedabad
    "302001", "302017",            # Jaipur
    "682001", "682024",            # Kochi
)


def _subtract_years(ref: date, years: int) -> date:
    """Return ``ref`` minus ``years``, clamping Feb 29 to Feb 28."""
    try:
        return ref.replace(year=ref.year - years)
    except ValueError:
        return ref.replace(year=ref.year - years, day=28)


def _random_date(rng: random.Random, start: date, end: date) -> date:
    """Return a uniform random date in ``[start, end]``."""
    if start >= end:
        return start
    delta_days = (end - start).days
    return start + timedelta(days=rng.randint(0, delta_days))


def _calculate_age(dob: date, ref: date) -> int:
    """Return completed years of age as of ``ref``."""
    return ref.year - dob.year - ((ref.month, ref.day) < (dob.month, dob.day))


def _generate_kyc_fields(
    cust_gender: str,
    creation_date: date,
    kyc_rng: random.Random,
    today: date,
) -> tuple[str, str]:
    """Generate RISK_CATEGORY and LAST_KYC_UPDATE_DATE using an isolated RNG.

    Using a separate RNG ensures existing columns remain byte-for-byte identical
    to the pre-2D-0 dataset.
    """
    if cust_gender == "O":
        risk_category = kyc_rng.choices(["L", "M", "H"], weights=[0.35, 0.42, 0.23])[0]
    else:
        risk_category = kyc_rng.choices(["L", "M", "H"], weights=[0.78, 0.17, 0.05])[0]

    if creation_date >= today or kyc_rng.random() < 0.25:
        last_kyc_update_date = creation_date
    else:
        last_kyc_update_date = _random_date(kyc_rng, creation_date + timedelta(days=1), today)

    return risk_category, last_kyc_update_date.isoformat()


def _generate_customer_row(
    index: int,
    fake: Faker,
    rng: random.Random,
    today: date,
    kyc_rng: random.Random | None = None,
) -> dict[str, str]:
    """Generate a single consistent customer record."""
    ucic = f"UC{index:06d}"
    is_non_individual = rng.random() < 0.10

    if is_non_individual:
        customer_name = fake.company()
        cust_gender = "O"
        dob_doi = _random_date(rng, date(1950, 1, 1), today)
        minor_flag = "NA"
        senior_citizen_flag = "NA"
    else:
        customer_name = fake.name()
        cust_gender = rng.choices(["M", "F", "T"], weights=[0.49, 0.49, 0.02])[0]
        bucket = rng.choices(
            ["minor", "adult", "senior", "super_senior"],
            weights=[0.10, 0.65, 0.18, 0.07],
        )[0]
        min_age, max_age = {
            "minor": (1, 17),
            "adult": (18, 59),
            "senior": (60, 79),
            "super_senior": (80, 95),
        }[bucket]
        start_dob = _subtract_years(today, max_age + 1) + timedelta(days=1)
        end_dob = _subtract_years(today, min_age)
        dob_doi = _random_date(rng, start_dob, end_dob)

        age = _calculate_age(dob_doi, today)
        minor_flag = "Y" if age < 18 else "N"
        if age >= 80:
            senior_citizen_flag = "SS"
        elif age >= 60:
            senior_citizen_flag = "S"
        else:
            senior_citizen_flag = "N"

    fifteen_years_ago = _subtract_years(today, 15)
    if dob_doi >= fifteen_years_ago or rng.random() < 0.90:
        creation_start = max(dob_doi, fifteen_years_ago)
        creation_end = today
    else:
        creation_start = dob_doi
        creation_end = fifteen_years_ago
    creation_date = _random_date(rng, creation_start, creation_end)

    mobile_number = f"{rng.choice('6789')}{rng.randint(0, 999999999):09d}"
    pincode = rng.choice(INDIAN_PINCODES)

    if kyc_rng is None:
        kyc_rng = random.Random(SEED + index)
    risk_category, last_kyc_update_date = _generate_kyc_fields(
        cust_gender=cust_gender,
        creation_date=creation_date,
        kyc_rng=kyc_rng,
        today=today,
    )

    return {
        "UCIC": ucic,
        "CUSTOMER_NAME": customer_name,
        "CUST_GENDER": cust_gender,
        "DOB_DOI": dob_doi.isoformat(),
        "MINOR_FLAG": minor_flag,
        "SENIOR_CITIZEN_FLAG": senior_citizen_flag,
        "MOBILE_NUMBER": mobile_number,
        "COM_AREA_PINCODE": pincode,
        "CUSTOMER_CREATION_DATE": creation_date.isoformat(),
        "RISK_CATEGORY": risk_category,
        "LAST_KYC_UPDATE_DATE": last_kyc_update_date,
    }


def seed_database(
    db_path: Path | str,
    dictionary_path: Path | str = DEFAULT_DICTIONARY_PATH,
    row_count: int = ROW_COUNT,
    seed: int = SEED,
    reference_date: date = SEED_REFERENCE_DATE,
) -> int:
    """Drop and recreate the ``customer`` table and insert ``row_count`` rows."""
    dict_df = pd.read_csv(dictionary_path)
    dict_columns = [str(col).strip() for col in dict_df["COLUMN_NAME"].tolist()]

    column_defs = ["UCIC TEXT PRIMARY KEY"] + [f"{col} TEXT" for col in dict_columns]
    create_sql = f"CREATE TABLE customer ({', '.join(column_defs)})"

    all_columns = ["UCIC"] + dict_columns
    placeholders = ", ".join(f":{col}" for col in all_columns)
    insert_sql = f"INSERT INTO customer ({', '.join(all_columns)}) VALUES ({placeholders})"

    Faker.seed(seed)
    fake = Faker("en_IN")
    rng = random.Random(seed)
    kyc_rng = random.Random(seed + 1)
    today = min(reference_date, date.today())

    rows = [
        _generate_customer_row(i, fake, rng, today, kyc_rng=kyc_rng)
        for i in range(1, row_count + 1)
    ]

    engine = get_engine(db_path)
    try:
        with engine.begin() as conn:
            conn.execute(text("DROP TABLE IF EXISTS customer"))
            conn.execute(text(create_sql))
            conn.execute(text(insert_sql), rows)
    finally:
        engine.dispose()

    return len(rows)


if __name__ == "__main__":
    cfg = load_config()
    inserted = seed_database(cfg.db_path)
    print(f"Seeded {inserted} rows into {cfg.db_path}")
