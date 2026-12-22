"""The hybrid rule-extraction prompt keeps breakdowns, uses flag columns, and nulls data_question when data is missing."""

from chat.hybrid import RULE_EXTRACTION_SYSTEM_PROMPT_TEMPLATE as PROMPT


def test_prompt_keeps_group_by_breakdown() -> None:
    assert '"in each", "for each", "per", or "by"' in PROMPT
    assert "grouped by RISK_CATEGORY" in PROMPT


def test_prompt_uses_flag_columns_not_age() -> None:
    assert "SENIOR_CITIZEN_FLAG IN ('S', 'SS')" in PROMPT
    assert "instead of computing age" in PROMPT


def test_prompt_overdue_uses_interval_only() -> None:
    assert "test ONLY the updation interval" in PROMPT


def test_prompt_nulls_data_question_when_core_data_missing() -> None:
    assert "set `data_question` to null and explain the gap in `missing_data`" in PROMPT


def test_prompt_still_formats() -> None:
    assert "{schema_no_samples}" in PROMPT
    PROMPT.format(schema_no_samples="customer(UCIC TEXT)")
