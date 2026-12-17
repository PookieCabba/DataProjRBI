"""Pytest suite for rag.answerer (mocked retrieval and LLM, zero real API calls)."""

import json
from pathlib import Path

import pytest

from config import Config
from rag.answerer import (
    _fetch_referenced_chunks,
    _parse_llm_json,
    answer,
    normalize_citation,
)


def _test_config(min_score: float = 0.55) -> Config:
    return Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="test-model",
        db_path=Path("data/nl2sql.db"),
        max_rows=500,
        query_timeout_seconds=10,
        rag_top_k=5,
        rag_min_score=min_score,
    )


def test_low_score_skips_llm_and_sets_unsupported(monkeypatch: pytest.MonkeyPatch) -> None:
    """When best dense_score < RAG_MIN_SCORE, return low_score without calling LLM."""
    monkeypatch.setattr(
        "rag.answerer.search",
        lambda q, k=5, config=None: [
            {
                "para_path": "1",
                "pages": "4",
                "text": "Title...",
                "dense_score": 0.41,
                "fused_score": 0.41,
                "score": 0.41,
                "refs": [],
            }
        ],
    )
    called = False

    def fail_if_called(*args: object, **kwargs: object) -> str:
        nonlocal called
        called = True
        return "{}"

    monkeypatch.setattr("rag.answerer.generate", fail_if_called)

    res = answer("What is the capital of France?", config=_test_config(min_score=0.55))
    assert res["supported"] is False
    assert res["coverage"] == "none"
    assert res["reason"] == "low_score"
    assert "The Directions do not give a direct answer to this" in res["answer"]
    assert res["citations"] == []
    assert called is False


def test_answer_parses_fenced_json_and_fetches_refs(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Fetches up to 2 extra referenced chunks and parses fenced JSON with citations."""
    chunks_file = tmp_path / "chunks.jsonl"
    chunks_file.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "para_path": "23",
                        "page_start": 26,
                        "page_end": 27,
                        "text": "Para 23 CDD rules...",
                        "refs": ["24"],
                    }
                ),
                json.dumps(
                    {
                        "para_path": "26",
                        "page_start": 31,
                        "page_end": 31,
                        "text": "Para 26 V-CIP...",
                        "refs": [],
                    }
                ),
                json.dumps(
                    {
                        "para_path": "27",
                        "page_start": 32,
                        "page_end": 32,
                        "text": "Para 27 V-CIP infra...",
                        "refs": [],
                    }
                ),
            ]
        ),
        encoding="utf-8",
    )

    retrieved = [
        {
            "para_path": "25(6)",
            "pages": "31",
            "text": "Cannot operate > 1 year unless Para 23 or 26 and 27.",
            "dense_score": 0.85,
            "fused_score": 0.032,
            "score": 0.032,
            "refs": ["23", "26", "27"],
        }
    ]
    extras = _fetch_referenced_chunks(retrieved, chunks_path=chunks_file, max_extra=2)
    assert [e["para_path"] for e in extras] == ["23", "26"]

    monkeypatch.setattr("rag.answerer.search", lambda q, k=5, config=None: retrieved)
    monkeypatch.setattr(
        "rag.answerer.generate",
        lambda *args, **kwargs: (
            '```json\n{"answer": "In the Updated as on November 27, 2026 version, '
            'OTP e-KYC accounts cannot operate over 1 year [Para 25(6), p. 31].", '
            '"cited_paras": ["25(6)", "23"], "supported": true}\n```'
        ),
    )

    res = answer(
        "Can OTP e-KYC accounts operate indefinitely?",
        config=_test_config(),
        chunks_path=chunks_file,
    )
    assert res["supported"] is True
    assert len(res["chunks_used"]) == 3
    assert res["citations"] == [
        {"para_path": "25(6)", "pages": "31"},
        {"para_path": "23", "pages": "26-27"},
    ]


def test_parse_llm_json_fallback() -> None:
    """Malformed non-JSON falls back cleanly without raising."""
    ans, cited, coverage, parts, is_truncated = _parse_llm_json("The Directions do not specify this.")
    assert ans == "The Directions do not specify this."
    assert cited == []
    assert coverage == "none"
    assert parts == []
    assert is_truncated is False


def test_empty_cited_paras_falls_back_to_inline_tags(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """When cited_paras is empty, extract [Para X, p. N] tags from answer text."""
    chunks_file = tmp_path / "chunks.jsonl"
    chunks_file.write_text("", encoding="utf-8")

    retrieved = [
        {
            "para_path": "42(1)",
            "pages": "42",
            "text": "High-risk every 2 years...",
            "dense_score": 0.85,
            "fused_score": 0.85,
            "score": 0.85,
            "refs": [],
        }
    ]
    monkeypatch.setattr("rag.answerer.search", lambda q, k=5, config=None: retrieved)
    monkeypatch.setattr(
        "rag.answerer.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "answer": "High-risk customers require updation every 2 years [Para 42(1), p. 42].",
                "cited_paras": [],
                "supported": True,
            }
        ),
    )

    res = answer("What is the high-risk KYC interval?", config=_test_config(), chunks_path=chunks_file)
    assert res["citations"] == [{"para_path": "42(1)", "pages": "42"}]
    assert res["unverified_citations"] == []


def test_unverified_citations_captured_separately(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Cited paras not present in chunks_used are placed in unverified_citations."""
    chunks_file = tmp_path / "chunks.jsonl"
    chunks_file.write_text("", encoding="utf-8")

    retrieved = [
        {
            "para_path": "42(1)",
            "pages": "42",
            "text": "High-risk every 2 years...",
            "dense_score": 0.85,
            "fused_score": 0.85,
            "score": 0.85,
            "refs": [],
        }
    ]
    monkeypatch.setattr("rag.answerer.search", lambda q, k=5, config=None: retrieved)
    monkeypatch.setattr(
        "rag.answerer.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "answer": "High-risk every 2 years [Para 42(1), p. 42].",
                "cited_paras": ["42(1)", "99(9)"],
                "supported": True,
            }
        ),
    )

    res = answer("What is the high-risk KYC interval?", config=_test_config(), chunks_path=chunks_file)
    assert res["citations"] == [{"para_path": "42(1)", "pages": "42"}]
    assert res["unverified_citations"] == ["99(9)"]


def test_normalize_citation_formats() -> None:
    """normalize_citation strips brackets, Para/Paragraph prefixes, page suffixes, and splits."""
    assert normalize_citation("Para 42(1), p. 42") == [("42(1)", "42")]
    assert normalize_citation("[Para 42(3)(v), p. 43]") == [("42(3)(v)", "43")]
    assert normalize_citation("paragraph 65(2)") == [("65(2)", None)]
    assert normalize_citation("Paras 23 and 65(10)") == [("23", None), ("65(10)", None)]
    assert normalize_citation("Para 65(2), p. 62-63") == [("65(2)", "62-63")]
    assert normalize_citation("[Para 65(2), pp. 62–63]") == [("65(2)", "62-63")]


def test_partial_coverage_sets_supported_true(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """coverage='partial' derives supported=True and keeps verified citations."""
    chunks_file = tmp_path / "chunks.jsonl"
    chunks_file.write_text("", encoding="utf-8")

    retrieved = [
        {
            "para_path": "42(1)",
            "pages": "42",
            "text": "High-risk every 2 years...",
            "dense_score": 0.85,
            "fused_score": 0.85,
            "score": 0.85,
            "refs": [],
        }
    ]
    monkeypatch.setattr("rag.answerer.search", lambda q, k=5, config=None: retrieved)
    monkeypatch.setattr(
        "rag.answerer.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "answer": "High-risk is 2 years [Para 42(1), p. 42]. Penalty amount is not covered.",
                "cited_paras": ["42(1)"],
                "coverage": "partial",
            }
        ),
    )

    res = answer("High-risk interval and fine?", config=_test_config(), chunks_path=chunks_file)
    assert res["coverage"] == "partial"
    assert res["supported"] is True
    assert res["reason"] == "ok"
    assert res["citations"] == [{"para_path": "42(1)", "pages": "42"}]


def test_low_fused_score_with_high_dense_score_is_not_rejected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Low fused_score (RRF ~0.016) with high dense_score passes RAG_MIN_SCORE check."""
    chunks_file = tmp_path / "chunks.jsonl"
    chunks_file.write_text("", encoding="utf-8")

    retrieved = [
        {
            "para_path": "42(1)",
            "pages": "42",
            "text": "High-risk every 2 years...",
            "dense_score": 0.82,
            "fused_score": 0.016,
            "score": 0.016,
            "refs": [],
        }
    ]
    monkeypatch.setattr("rag.answerer.search", lambda q, k=5, config=None: retrieved)
    monkeypatch.setattr(
        "rag.answerer.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "answer": "High-risk every 2 years [Para 42(1), p. 42].",
                "cited_paras": ["42(1)"],
                "coverage": "full",
            }
        ),
    )

    res = answer("High-risk interval?", config=_test_config(min_score=0.55), chunks_path=chunks_file)
    assert res["reason"] == "ok"
    assert res["coverage"] == "full"
    assert res["supported"] is True


def test_llm_error_never_becomes_coverage_none(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """LLM/network exception sets reason='error: ...' and coverage='error' (never 'none')."""
    chunks_file = tmp_path / "chunks.jsonl"
    chunks_file.write_text("", encoding="utf-8")

    retrieved = [
        {
            "para_path": "42(1)",
            "pages": "42",
            "text": "High-risk every 2 years...",
            "dense_score": 0.82,
            "fused_score": 0.82,
            "score": 0.82,
            "refs": [],
        }
    ]
    monkeypatch.setattr("rag.answerer.search", lambda q, k=5, config=None: retrieved)

    monkeypatch.setattr("rag.answerer.time.sleep", lambda s: None)

    def boom(*args: object, **kwargs: object) -> str:
        raise RuntimeError("503 UNAVAILABLE")

    monkeypatch.setattr("rag.answerer.generate", boom)

    res = answer("High-risk interval?", config=_test_config(min_score=0.55), chunks_path=chunks_file)
    assert res["coverage"] == "error"
    assert res["supported"] is False
    assert res["reason"] == "service_busy"


def test_parts_derives_partial_and_overrides_contradicting_coverage(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A two-part question with one uncovered part yields coverage='partial' even if model says 'full'."""
    chunks_file = tmp_path / "chunks.jsonl"
    chunks_file.write_text("", encoding="utf-8")

    retrieved = [
        {
            "para_path": "42(1)",
            "pages": "42",
            "text": "High-risk every 2 years...",
            "dense_score": 0.82,
            "fused_score": 0.82,
            "score": 0.82,
            "refs": [],
        }
    ]
    monkeypatch.setattr("rag.answerer.search", lambda q, k=5, config=None: retrieved)
    monkeypatch.setattr(
        "rag.answerer.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "parts": [
                    {
                        "question_part": "High-risk interval",
                        "covered": True,
                        "answer": "2 years [Para 42(1), p. 42].",
                    },
                    {"question_part": "Fine amount", "covered": False, "answer": "Not specified."},
                ],
                "answer": "High-risk is 2 years [Para 42(1), p. 42]. Fine amount is not specified.",
                "cited_paras": ["42(1)"],
                "coverage": "full",
            }
        ),
    )

    res = answer("High-risk interval and fine?", config=_test_config(), chunks_path=chunks_file)
    assert res["coverage"] == "partial"
    assert res["supported"] is True
    assert res["reason"] == "ok"
    assert len(res["parts"]) == 2


def test_malformed_parts_falls_back_and_truncated_json_detected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Malformed parts falls back to model coverage; unclosed JSON returns reason='truncated'."""
    chunks_file = tmp_path / "chunks.jsonl"
    chunks_file.write_text("", encoding="utf-8")

    retrieved = [
        {
            "para_path": "42(1)",
            "pages": "42",
            "text": "High-risk every 2 years...",
            "dense_score": 0.82,
            "fused_score": 0.82,
            "score": 0.82,
            "refs": [],
        }
    ]
    monkeypatch.setattr("rag.answerer.search", lambda q, k=5, config=None: retrieved)

    # Malformed parts (missing boolean covered) falls back to coverage='full'
    monkeypatch.setattr(
        "rag.answerer.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "parts": [{"question_part": "Q1"}],
                "answer": "High-risk is 2 years [Para 42(1), p. 42].",
                "cited_paras": ["42(1)"],
                "coverage": "full",
            }
        ),
    )
    res_fallback = answer("High-risk interval?", config=_test_config(), chunks_path=chunks_file)
    assert res_fallback["coverage"] == "full"
    assert res_fallback["parts"] == []

    # Truncated/unclosed JSON returns reason='truncated'
    monkeypatch.setattr(
        "rag.answerer.generate",
        lambda *args, **kwargs: '```json\n{"parts": [{"question_part": "Q1", "covered": true',
    )
    res_trunc = answer("High-risk interval?", config=_test_config(), chunks_path=chunks_file)
    assert res_trunc["reason"] == "truncated"
    assert res_trunc["coverage"] == "error"
    assert res_trunc["supported"] is False


def test_part_without_valid_citation_becomes_uncovered(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Two-part question where model marks both covered but 2nd lacks citation -> partial."""
    chunks_file = tmp_path / "chunks.jsonl"
    chunks_file.write_text("", encoding="utf-8")

    retrieved = [
        {
            "para_path": "42(1)",
            "pages": "42",
            "text": "High-risk every 2 years...",
            "dense_score": 0.85,
            "fused_score": 0.85,
            "score": 0.85,
            "refs": [],
        }
    ]
    monkeypatch.setattr("rag.answerer.search", lambda q, k=5, config=None: retrieved)
    monkeypatch.setattr(
        "rag.answerer.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "parts": [
                    {
                        "question_part": "High-risk interval",
                        "covered": True,
                        "answer": "Every 2 years [Para 42(1), p. 42].",
                    },
                    {
                        "question_part": "Penalty amount",
                        "covered": True,
                        "answer": "Up to Rs 1 lakh.",
                    },
                ],
                "answer": "High-risk is every 2 years [Para 42(1), p. 42]. Penalty is Rs 1 lakh.",
                "cited_paras": ["42(1)"],
                "coverage": "full",
            }
        ),
    )

    res = answer("High-risk interval and penalty?", config=_test_config(), chunks_path=chunks_file)
    assert res["coverage"] == "partial"
    assert res["supported"] is True
    assert res["parts"][0]["covered"] is True
    assert res["parts"][1]["covered"] is False
    assert "Penalty amount" in res["answer"]


def test_answer_chunk_token_budget_keeps_top_chunk_and_caps_chunks(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Chunks are added in score order within answer_chunk_token_budget, always keeping top chunk."""
    chunks_file = tmp_path / "chunks.jsonl"
    chunks_file.write_text("", encoding="utf-8")

    # Each chunk is ~250 tokens (1000 chars); budget 300 keeps top chunk + drops 2nd & 3rd.
    retrieved = [
        {"para_path": "42(1)", "pages": "42", "text": "A" * 980, "dense_score": 0.90, "refs": []},
        {"para_path": "42(2)", "pages": "42", "text": "B" * 980, "dense_score": 0.85, "refs": []},
        {"para_path": "42(3)", "pages": "42", "text": "C" * 980, "dense_score": 0.80, "refs": []},
    ]
    monkeypatch.setattr("rag.answerer.search", lambda q, k=5, config=None: retrieved)

    captured_prompt: dict[str, str] = {}

    def fake_generate(system_prompt: str, user_prompt: str, **kwargs: object) -> str:
        captured_prompt["user"] = user_prompt
        return json.dumps(
            {
                "parts": [
                    {
                        "question_part": "High-risk interval",
                        "covered": True,
                        "answer": "Every 2 years [Para 42(1), p. 42].",
                    }
                ],
                "answer": "Every 2 years [Para 42(1), p. 42].",
                "cited_paras": ["42(1)"],
                "coverage": "full",
            }
        )

    monkeypatch.setattr("rag.answerer.generate", fake_generate)

    cfg = Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="test-model",
        db_path=Path("data/nl2sql.db"),
        max_rows=500,
        query_timeout_seconds=10,
        rag_min_score=0.55,
        answer_chunk_token_budget=300,
    )
    res = answer("High-risk interval?", config=cfg, chunks_path=chunks_file)
    assert [c["para_path"] for c in res["chunks_used"]] == ["42(1)"]
    assert "[Para 42(1), p. 42]" in captured_prompt["user"]
    assert "[Para 42(2), p. 42]" not in captured_prompt["user"]
    assert res["citations"] == [{"para_path": "42(1)", "pages": "42"}]


def test_system_prompt_forbids_ungrounded_abbreviation_expansion() -> None:
    """System prompt instructs not to expand abbreviations unless given in the excerpt."""
    from rag.answerer import ANSWERER_SYSTEM_PROMPT

    assert "never expand an abbreviation" in ANSWERER_SYSTEM_PROMPT.lower()
    assert "exact wording of the excerpts for defined terms" in ANSWERER_SYSTEM_PROMPT.lower()


def test_answer_uses_search_multi_when_sub_questions_given(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Non-empty sub_questions dispatches to search_multi([question] + sub_questions)."""
    chunks_file = tmp_path / "chunks.jsonl"
    chunks_file.write_text("", encoding="utf-8")

    called_queries: list[list[str]] = []

    def fake_search_multi(queries: list[str], k=None, config=None) -> list[dict]:
        called_queries.append(queries)
        return [
            {
                "id": "c1",
                "para_path": "54",
                "pages": "56",
                "text": "No restriction merely for filing STR.",
                "dense_score": 0.85,
                "fused_score": 0.85,
                "score": 0.85,
                "refs": [],
            }
        ]

    monkeypatch.setattr("rag.answerer.search_multi", fake_search_multi)
    monkeypatch.setattr(
        "rag.answerer.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "parts": [{"question_part": "STR freeze", "covered": True, "answer": "No [Para 54, p. 56]."}],
                "answer": "No restriction merely for filing STR [Para 54, p. 56].",
                "cited_paras": ["54"],
                "coverage": "full",
            }
        ),
    )

    res = answer(
        "Can banks freeze on STR?",
        sub_questions=["STR filing restriction", "debit hold SOP"],
        config=_test_config(),
        chunks_path=chunks_file,
    )
    assert called_queries == [["Can banks freeze on STR?", "STR filing restriction", "debit hold SOP"]]
    assert res["coverage"] == "full"
    assert res["reason"] == "ok"


def test_truncated_retries_once_with_double_tokens(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """First truncated then complete -> complete answer; two truncated -> reason='truncated'."""
    chunks_file = tmp_path / "chunks.jsonl"
    chunks_file.write_text("", encoding="utf-8")

    retrieved = [
        {
            "para_path": "42(1)",
            "pages": "42",
            "text": "High-risk every 2 years...",
            "dense_score": 0.82,
            "fused_score": 0.82,
            "score": 0.82,
            "refs": [],
        }
    ]
    monkeypatch.setattr("rag.answerer.search", lambda q, k=5, config=None: retrieved)

    token_limits: list[int | None] = []
    responses = iter(
        [
            '{"parts": [{"question_part": "Q1", "covered": true',
            json.dumps(
                {
                    "parts": [{"question_part": "Q1", "covered": True, "answer": "2 years [Para 42(1), p. 42]."}],
                    "answer": "High-risk is 2 years [Para 42(1), p. 42].",
                    "cited_paras": ["42(1)"],
                    "coverage": "full",
                }
            ),
        ]
    )

    def fake_generate(*args, **kwargs) -> str:
        token_limits.append(kwargs.get("max_output_tokens"))
        return next(responses)

    monkeypatch.setattr("rag.answerer.generate", fake_generate)
    res_ok = answer("High-risk interval?", config=_test_config(), chunks_path=chunks_file)
    assert token_limits == [3000, 6000]
    assert res_ok["reason"] == "ok"
    assert res_ok["coverage"] == "full"

    monkeypatch.setattr(
        "rag.answerer.generate",
        lambda *args, **kwargs: '{"parts": [{"question_part": "Q1", "covered": true',
    )
    res_trunc = answer("High-risk interval?", config=_test_config(), chunks_path=chunks_file)
    assert res_trunc["reason"] == "truncated"
    assert res_trunc["coverage"] == "error"
    assert res_trunc["supported"] is False


def test_part_without_valid_citation_becomes_uncovered(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Two-part question where model marks both covered but 2nd lacks citation -> partial."""
    chunks_file = tmp_path / "chunks.jsonl"
    chunks_file.write_text("", encoding="utf-8")

    retrieved = [
        {
            "para_path": "42(1)",
            "pages": "42",
            "text": "High-risk every 2 years...",
            "dense_score": 0.85,
            "fused_score": 0.85,
            "score": 0.85,
            "refs": [],
        }
    ]
    monkeypatch.setattr("rag.answerer.search", lambda q, k=5, config=None: retrieved)
    monkeypatch.setattr(
        "rag.answerer.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "parts": [
                    {
                        "question_part": "High-risk interval",
                        "covered": True,
                        "answer": "Every 2 years [Para 42(1), p. 42].",
                    },
                    {
                        "question_part": "Penalty amount",
                        "covered": True,
                        "answer": "Up to Rs 1 lakh.",
                    },
                ],
                "answer": "High-risk is every 2 years [Para 42(1), p. 42]. Penalty is Rs 1 lakh.",
                "cited_paras": ["42(1)"],
                "coverage": "full",
            }
        ),
    )

    res = answer("High-risk interval and penalty?", config=_test_config(), chunks_path=chunks_file)
    assert res["coverage"] == "partial"
    assert res["supported"] is True
    assert res["parts"][0]["covered"] is True
    assert res["parts"][1]["covered"] is False
    assert "Penalty amount" in res["answer"]


def test_answer_chunk_token_budget_keeps_top_chunk_and_caps_chunks(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Chunks are added in score order within answer_chunk_token_budget, always keeping top chunk."""
    chunks_file = tmp_path / "chunks.jsonl"
    chunks_file.write_text("", encoding="utf-8")

    # Each chunk is ~250 tokens (1000 chars); budget 300 keeps top chunk + drops 2nd & 3rd.
    retrieved = [
        {"para_path": "42(1)", "pages": "42", "text": "A" * 980, "dense_score": 0.90, "refs": []},
        {"para_path": "42(2)", "pages": "42", "text": "B" * 980, "dense_score": 0.85, "refs": []},
        {"para_path": "42(3)", "pages": "42", "text": "C" * 980, "dense_score": 0.80, "refs": []},
    ]
    monkeypatch.setattr("rag.answerer.search", lambda q, k=5, config=None: retrieved)

    captured_prompt: dict[str, str] = {}

    def fake_generate(system_prompt: str, user_prompt: str, **kwargs: object) -> str:
        captured_prompt["user"] = user_prompt
        return json.dumps(
            {
                "parts": [
                    {
                        "question_part": "High-risk interval",
                        "covered": True,
                        "answer": "Every 2 years [Para 42(1), p. 42].",
                    }
                ],
                "answer": "Every 2 years [Para 42(1), p. 42].",
                "cited_paras": ["42(1)"],
                "coverage": "full",
            }
        )

    monkeypatch.setattr("rag.answerer.generate", fake_generate)

    cfg = Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="test-model",
        db_path=Path("data/nl2sql.db"),
        max_rows=500,
        query_timeout_seconds=10,
        rag_min_score=0.55,
        answer_chunk_token_budget=300,
    )
    res = answer("High-risk interval?", config=cfg, chunks_path=chunks_file)
    assert [c["para_path"] for c in res["chunks_used"]] == ["42(1)"]
    assert "[Para 42(1), p. 42]" in captured_prompt["user"]
    assert "[Para 42(2), p. 42]" not in captured_prompt["user"]
    assert res["citations"] == [{"para_path": "42(1)", "pages": "42"}]

