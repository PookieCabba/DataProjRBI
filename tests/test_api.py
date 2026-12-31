"""Pytest suite for FastAPI HTTP endpoints in api.main using TestClient."""

from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient
import numpy as np
import pandas as pd
import pytest

from api.main import _to_json_value, app
from config import Config


def _test_config() -> Config:
    """Build a test Config pointing at the local seeded database."""
    return Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="test-model",
        db_path=Path("data/nl2sql.db"),
        max_rows=500,
        query_timeout_seconds=10,
    )


def test_health_and_schema(monkeypatch: pytest.MonkeyPatch) -> None:
    """GET /api/health and GET /api/schema return expected payloads."""
    monkeypatch.setattr("api.main.load_config", _test_config)
    client = TestClient(app)

    health_resp = client.get("/api/health")
    assert health_resp.status_code == 200
    assert health_resp.json() == {"status": "ok"}

    schema_resp = client.get("/api/schema")
    assert schema_resp.status_code == 200
    assert "Table: customer" in schema_resp.json()["schema_text"]


def test_ask_returns_expected_shape_with_mock_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    """POST /api/ask returns full JSON-safe response shape using mocked LLM calls."""
    monkeypatch.setattr("api.main.load_config", _test_config)

    def fake_sql_generate(
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        config: Config | None = None,
    ) -> str:
        return (
            "SELECT CUST_GENDER, COUNT(*) AS customer_count "
            "FROM customer GROUP BY CUST_GENDER ORDER BY customer_count DESC"
        )

    def fake_explainer_generate(
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        config: Config | None = None,
    ) -> str:
        return "Female and male customers make up the majority of the 1,000 customer records."

    def fake_chart_generate(
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        config: Config | None = None,
    ) -> str:
        return (
            '{"chart": "bar", "x": "CUST_GENDER", "y": "customer_count", '
            '"title": "Customers by Gender"}'
        )

    monkeypatch.setattr("pipeline.sql_generator.generate", fake_sql_generate)
    monkeypatch.setattr("pipeline.explainer.generate", fake_explainer_generate)
    monkeypatch.setattr("pipeline.charts.generate", fake_chart_generate)

    client = TestClient(app)
    resp = client.post("/api/ask", json={"question": "Break down customer counts by gender."})
    assert resp.status_code == 200

    data = resp.json()
    assert set(data.keys()) == {
        "question",
        "sql",
        "columns",
        "rows",
        "row_count",
        "explanation",
        "chart",
        "attempts",
        "error",
        "cache",
        "models_used",
    }
    assert data["question"] == "Break down customer counts by gender."
    assert data["sql"].startswith("SELECT CUST_GENDER")
    assert data["columns"] == ["CUST_GENDER", "customer_count"]
    assert data["row_count"] == len(data["rows"]) == 4
    assert isinstance(data["explanation"], str) and len(data["explanation"]) > 0
    assert data["chart"]["spec"]["chart"] == "bar"
    assert isinstance(data["chart"]["figure"], dict)
    assert "data" in data["chart"]["figure"]
    assert data["attempts"] == []
    assert data["error"] is None


@pytest.mark.parametrize("bad_question", ["", "   ", "x" * 501])
def test_ask_rejects_empty_or_too_long_question(bad_question: str) -> None:
    """POST /api/ask rejects empty, whitespace-only, and >500-char questions."""
    client = TestClient(app)
    resp = client.post("/api/ask", json={"question": bad_question})
    assert resp.status_code == 422


def test_ask_pipeline_failure_returns_200_with_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pipeline failures (e.g. CANNOT_ANSWER) return HTTP 200 with error populated."""
    monkeypatch.setattr("api.main.load_config", _test_config)
    monkeypatch.setattr(
        "pipeline.sql_generator.generate",
        lambda *args, **kwargs: "CANNOT_ANSWER",
    )

    client = TestClient(app)
    resp = client.post("/api/ask", json={"question": "What is the loan balance?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["error"] is not None
    assert data["chart"] is None
    assert data["row_count"] == 0
    assert len(data["attempts"]) == 1


def test_to_json_value_handles_special_types() -> None:
    """_to_json_value converts numpy scalars, NaN/NaT, and dates to JSON-safe values."""
    assert _to_json_value(np.int64(42)) == 42
    assert _to_json_value(np.float64(3.5)) == 3.5
    assert _to_json_value(float("nan")) is None
    assert _to_json_value(pd.NaT) is None
    assert _to_json_value(date(2025, 1, 15)) == "2025-01-15"
    assert _to_json_value(pd.Timestamp("2025-01-15")) == "2025-01-15T00:00:00"

