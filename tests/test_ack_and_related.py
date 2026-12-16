"""Mocked unit tests for ack route, related_sections on coverage=none, and concept questions."""

import json
from pathlib import Path

import pytest

from chat import orchestrator, sessions
from chat.router import route_question
from config import Config
from rag.answerer import answer as rag_answer
from rag.answerer import extract_concept_term


def _test_config() -> Config:
    return Config(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="test-model",
        db_path=Path("data/nl2sql.db"),
        max_rows=500,
        query_timeout_seconds=10,
        rag_min_score=0.70,
    )


@pytest.fixture(autouse=True)
def _clean_state() -> None:
    sessions.clear_all()
    orchestrator._last_related_sections.clear()


@pytest.mark.parametrize("msg", ["yes", "yess", "ok", "hmm", "thanks"])
def test_router_ack_route_for_confirmations_and_fillers(
    monkeypatch: pytest.MonkeyPatch, msg: str
) -> None:
    """Short confirmations/fillers route to 'ack' without calling the router LLM."""
    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: pytest.fail("LLM should not be called for deterministic ack"),
    )
    res = route_question(msg, history=[], config=_test_config())
    assert res["route"] == "ack"
    assert res["is_new_topic"] is False


def test_related_sections_threshold_and_shape_when_coverage_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """coverage=none returns up to 3 related_sections with dense_score >= 0.60 and no old hint."""
    cfg = _test_config()
    fake_chunks = [
        {
            "para_path": "10(1)",
            "pages": "10",
            "section": "Customer Acceptance Policy",
            "text": "Banks shall formulate a Customer Acceptance Policy.",
            "dense_score": 0.66,
        },
        {
            "para_path": "11(2)",
            "pages": "11",
            "section": "Risk Management",
            "text": "Risk categorization shall be undertaken based on parameters.",
            "dense_score": 0.62,
        },
        {
            "para_path": "12(1)",
            "pages": "12",
            "section": "Low Score Section",
            "text": "Should be excluded because score < 0.60.",
            "dense_score": 0.55,
        },
    ]
    monkeypatch.setattr("rag.answerer.search", lambda *args, **kwargs: fake_chunks)

    res = rag_answer("Does the circular cover crypto exchanges?", config=cfg)
    assert res["coverage"] == "none"
    assert len(res["related_sections"]) == 2
    assert res["related_sections"][0] == {
        "para_path": "10(1)",
        "pages": "10",
        "section_title": "Customer Acceptance Policy",
        "excerpt": "Banks shall formulate a Customer Acceptance Policy.",
    }
    assert "The Directions do not give a direct answer to this. Closest related sections:" in res["answer"]
    assert "12(1)" not in res["answer"]


def test_ack_route_restates_topic_and_offers_related_steps_without_retrieval(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ack route restates last topic and offers next steps from related_sections without retrieval."""
    cfg = _test_config()
    monkeypatch.setattr(
        "chat.router.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "route": "rules",
                "standalone_question": "Does the circular cover crypto exchanges?",
                "sub_questions": [],
                "is_new_topic": True,
                "reason": "rules",
            }
        ),
    )
    monkeypatch.setattr(
        "chat.orchestrator.rag_answer",
        lambda *args, **kwargs: {
            "answer": "The Directions do not give a direct answer to this. Closest related sections:\n- Para 10(1) (p. 10): CAP",
            "citations": [],
            "related_sections": [
                {
                    "para_path": "10(1)",
                    "pages": "10",
                    "section_title": "Customer Acceptance Policy",
                    "excerpt": "Banks shall formulate a CAP.",
                },
                {
                    "para_path": "11(2)",
                    "pages": "11",
                    "section_title": "Risk Management",
                    "excerpt": "Risk categorization.",
                },
            ],
            "coverage": "none",
            "reason": "low_score",
            "chunks_used": [],
        },
    )

    first = orchestrator.handle("s-ack", "crypto exchanges?", config=cfg)
    assert "If you meant something different" not in first.answer
    assert len(first.related_sections) == 2

    # Now fail loudly if retrieval is called on ack
    monkeypatch.setattr(
        "chat.orchestrator.rag_answer",
        lambda *args, **kwargs: pytest.fail("Retrieval must never run on ack"),
    )
    ack_resp = orchestrator.handle("s-ack", "yess", config=cfg)
    assert ack_resp.route == "ack"
    assert "Does the circular cover crypto exchanges?" in ack_resp.answer
    assert "Para 10(1)" in ack_resp.answer
    assert "Para 11(2)" in ack_resp.answer


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("What is beneficial owner?", "beneficial owner"),
        ("Define Video KYC", "Video KYC"),
        ("Meaning of money mule", "money mule"),
        ("Explain simplified due diligence", "simplified due diligence"),
        ("How many customers are in Pune?", None),
    ],
)
def test_concept_pattern_detection(question: str, expected: str | None) -> None:
    """Concept patterns extract <X> for definition/explanation questions."""
    assert extract_concept_term(question) == expected


def test_concept_question_adds_para5_and_para6_candidates(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Concept questions append Para 5 definition chunks and Para 6 chunks to chunks_used."""
    cfg = _test_config()
    chunks_file = tmp_path / "chunks.jsonl"
    chunks = [
        {
            "id": "p5",
            "para_path": "5(a)",
            "page_start": 5,
            "page_end": 5,
            "section": "Definitions",
            "defined_term": "Video KYC",
            "text": "Video KYC means an alternate method of customer identification.",
            "refs": [],
        },
        {
            "id": "p6",
            "para_path": "6(1)",
            "page_start": 6,
            "page_end": 6,
            "section": "General",
            "defined_term": "",
            "text": "Regulated entities shall apply general KYC obligations.",
            "refs": [],
        },
    ]
    chunks_file.write_text("\n".join(json.dumps(c) for c in chunks), encoding="utf-8")

    monkeypatch.setattr(
        "rag.answerer.search",
        lambda *args, **kwargs: [
            {
                "para_path": "18(1)",
                "pages": "18",
                "text": "V-CIP procedure details.",
                "dense_score": 0.80,
                "refs": [],
            }
        ],
    )
    monkeypatch.setattr(
        "rag.answerer.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "parts": [
                    {
                        "question_part": "What is Video KYC?",
                        "covered": True,
                        "answer": "The Directions do not define Video KYC in one line, but they describe it as follows [Para 5(a), p. 5].",
                    }
                ],
                "answer": "The Directions do not define Video KYC in one line, but they describe it as follows [Para 5(a), p. 5].",
                "cited_paras": ["5(a)"],
                "coverage": "partial",
            }
        ),
    )

    res = rag_answer("What is Video KYC?", config=cfg, chunks_path=chunks_file)
    para_paths = [c["para_path"] for c in res["chunks_used"]]
    assert "5(a)" in para_paths
    assert "6(1)" in para_paths
    assert res["coverage"] == "partial"


def test_related_sections_strip_parent_lead_in_and_allow_250_chars(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Related-section excerpts strip prepended parent lead-ins and cap at 250 chars."""
    cfg = _test_config()
    chunks_file = tmp_path / "chunks.jsonl"
    chunks_file.write_text("", encoding="utf-8")

    own_clause = (
        "(i) 'Aadhaar number' shall have the meaning assigned to it in clause (a) of "
        "section 2 of the Aadhaar (Targeted Delivery of Financial and Other Subsidies, "
        "Benefits and Services) Act, 2016 and includes any virtual identifier issued thereunder."
    )
    full_text_with_lead_in = (
        "5. In these Directions, unless the context otherwise requires, the following "
        "meanings are assigned to the terms herein:\n"
        "(1) Terms bearing meaning assigned in terms of PMLA:\n"
        f"{own_clause}"
    )
    monkeypatch.setattr(
        "rag.answerer.search",
        lambda *args, **kwargs: [
            {
                "para_path": "5(1)(i)",
                "pages": "4",
                "section": "C. Definitions",
                "text": full_text_with_lead_in,
                "dense_score": 0.65,
            }
        ],
    )
    monkeypatch.setattr(
        "rag.answerer.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "parts": [],
                "answer": "The Directions do not specify this.",
                "cited_paras": [],
                "coverage": "none",
            }
        ),
    )

    res = rag_answer("Does it cover crypto tokens?", config=cfg, chunks_path=chunks_file)
    assert res["coverage"] == "none"
    excerpt = res["related_sections"][0]["excerpt"]
    assert excerpt.startswith("(i) 'Aadhaar number'")
    assert "5. In these Directions" not in excerpt
    assert 140 < len(excerpt) <= 250


def test_what_is_question_with_no_definition_says_so_and_shows_nearest_definitions(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """'What is X' with no defining clause states so in one line and shows nearest definitions' own text."""
    cfg = _test_config()
    chunks_file = tmp_path / "chunks.jsonl"
    chunks_file.write_text("", encoding="utf-8")

    monkeypatch.setattr(
        "rag.answerer.search",
        lambda *args, **kwargs: [
            {
                "para_path": "5(1)(iv)",
                "pages": "5",
                "section": "C. Definitions",
                "text": (
                    "5. In these Directions, unless the context otherwise requires:\n"
                    "(1) Terms bearing meaning assigned in PMLA:\n"
                    "(iv) 'Beneficial Owner' means the natural person who ultimately owns or controls a customer."
                ),
                "dense_score": 0.66,
            },
            {
                "para_path": "5(2)(i)",
                "pages": "6",
                "section": "C. Definitions",
                "text": (
                    "5. In these Directions, unless the context otherwise requires:\n"
                    "(2) Other definitions:\n"
                    "(i) 'Customer' means a person who is engaged in a financial transaction with a bank."
                ),
                "dense_score": 0.63,
            },
        ],
    )
    monkeypatch.setattr(
        "rag.answerer.generate",
        lambda *args, **kwargs: json.dumps(
            {
                "parts": [{"question_part": "What is mule account?", "covered": False, "answer": ""}],
                "answer": "The Directions do not specify this.",
                "cited_paras": [],
                "coverage": "none",
            }
        ),
    )

    res = rag_answer("What is mule account?", config=cfg, chunks_path=chunks_file)
    assert res["coverage"] == "none"
    lines = res["answer"].splitlines()
    assert lines[0] == "No clause in the Directions defines 'mule account' itself. Nearest definitions:"
    assert "(iv) 'Beneficial Owner' means" in lines[1]
    assert "(i) 'Customer' means" in lines[2]
    assert "unless the context otherwise requires" not in res["answer"]

