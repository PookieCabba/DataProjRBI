"""Tests for chat/wiki_answerer.py, RULES_MODE config, and token breakdown accounting."""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chat.context import estimate_tokens
from chat.wiki_answerer import (
    DEFINITIONS_PAGE_PATH,
    WIKI_ANSWERER_SYSTEM_PROMPT,
    WIKI_CONTEXT_TOKEN_BUDGET,
    _build_wiki_user_prompt,
    budget_wiki_pages,
    get_rules_answer,
    is_definition_question,
    load_wiki_pages,
    parse_definition_rows,
    retrieve_wiki_context,
    select_definition_rows,
    select_wiki_pages,
    wiki_answer,
)
from config import Config, load_config
from eval.stress.run_stress import analyze_prompt_tokens


def _test_config(**overrides: Any) -> Config:
    base = dict(
        gemini_api_key="test-key",
        llm_provider="gemini",
        llm_model="gemini-test",
        db_path=Path("data/nl2sql.db"),
        max_rows=100,
        query_timeout_seconds=10,
        rules_mode="wiki",
        wiki_top_k=2,
    )
    base.update(overrides)
    return Config(**base)


def _make_mock_wiki(tmp_path: Path) -> tuple[Path, Path, Path]:
    """Create a small synthetic wiki directory, chunks.jsonl, and cache dir."""
    wiki_dir = tmp_path / "wiki"
    (wiki_dir / "topics").mkdir(parents=True)
    (wiki_dir / "data").mkdir(parents=True)
    (wiki_dir / "sources").mkdir(parents=True)

    (wiki_dir / "AGENTS.md").write_text("# Schema\n", encoding="utf-8")
    (wiki_dir / "index.md").write_text("# Index\n", encoding="utf-8")
    (wiki_dir / "log.md").write_text("# Log\n", encoding="utf-8")

    (wiki_dir / "topics" / "periodic-kyc.md").write_text(
        "---\n"
        "title: Periodic Updation of KYC\n"
        "type: topic\n"
        "summary: Risk-based periodic KYC updation intervals (2/8/10 years).\n"
        "sources:\n"
        "  - Para 42(1)\n"
        "related: []\n"
        "updated: 2026-12-21\n"
        "---\n\n"
        "# Periodic Updation of KYC\n\n"
        "High-risk every 2 years, medium every 8 years, low every 10 years [Para 42(1), p. 42].\n\n"
        "## Sources\n\n"
        "- [Para 42(1), p. 42] — Periodic KYC updation.\n",
        encoding="utf-8",
    )
    (wiki_dir / "topics" / "small-accounts.md").write_text(
        "---\n"
        "title: Small Accounts\n"
        "type: topic\n"
        "summary: Simplified bank account limits and 12-month validity.\n"
        "sources:\n"
        "  - Para 28(1)\n"
        "related: []\n"
        "updated: 2026-12-21\n"
        "---\n\n"
        "# Small Accounts\n\n"
        "Annual credits capped at Rs 1 lakh [Para 28(1), p. 36].\n\n"
        "## Sources\n\n"
        "- [Para 28(1), p. 36] — Small account credit cap.\n",
        encoding="utf-8",
    )
    (wiki_dir / "topics" / "sanctions.md").write_text(
        "---\n"
        "title: Sanctions Screening\n"
        "type: topic\n"
        "summary: Daily UNSC sanctions screening obligations.\n"
        "sources:\n"
        "  - Para 56(2)\n"
        "related: []\n"
        "updated: 2026-12-21\n"
        "---\n\n"
        "# Sanctions Screening\n\n"
        "Verify UNSC lists daily [Para 56(2), p. 56].\n\n"
        "## Sources\n\n"
        "- [Para 56(2), p. 56] — Daily UNSC check.\n",
        encoding="utf-8",
    )
    (wiki_dir / "data" / "definitions.md").write_text(
        "---\n"
        "title: Statutory Definitions\n"
        "type: data\n"
        "summary: Defined terms in Chapter I including OVD and Small Account.\n"
        "sources:\n"
        "  - Para 5(1)(xiv)\n"
        "related: []\n"
        "updated: 2026-12-21\n"
        "---\n\n"
        "# Definitions\n\n"
        "FULL_DEFINITIONS_SENTINEL_HEADER\n\n"
        "| Term | Definition | Citation |\n"
        "| --- | --- | --- |\n"
        "| OVD | Passport, driving licence, Aadhaar proof, Voter ID, NREGA, NPR | [Para 5(1)(xiv), pp. 8-9] |\n"
        "| Beneficial Owner (BO) | Natural person with >10% ownership in company or >15% in unincorporated association | [Para 5(1)(iv), pp. 5-6] |\n"
        "| Small Account | Savings account opened under Rule 9(5) with credit cap | [Para 5(1)(xix), p. 10] |\n"
        "| Shell Bank | Bank with no physical presence in country of incorporation | [Para 5(2)(xv), p. 14] |\n\n"
        "## Sources\n\n"
        "- [Para 5(1)(xiv), pp. 8-9] — OVD definition.\n",
        encoding="utf-8",
    )

    chunks_path = tmp_path / "chunks.jsonl"
    chunks = [
        {
            "id": "chunk_0019",
            "para_path": "5(1)(xiv)",
            "chapter": "Chapter I – Preliminary",
            "section": "C. Definitions",
            "page_start": 8,
            "page_end": 9,
            "text": "Officially Valid Document (OVD) means passport, driving licence...",
        },
        {
            "id": "chunk_0138",
            "para_path": "28(1)",
            "chapter": "Chapter VI",
            "section": "A. Individuals",
            "page_start": 36,
            "page_end": 36,
            "text": "Aggregate of all credits in a financial year does not exceed Rupees One Lakh.",
        },
        {
            "id": "chunk_0163",
            "para_path": "42(1)",
            "chapter": "Chapter VI",
            "section": "E. On-going Due Diligence",
            "page_start": 42,
            "page_end": 42,
            "text": "Periodic updation every two years for high-risk, eight for medium, ten for low.",
        },
        {
            "id": "chunk_0227",
            "para_path": "56(2)",
            "chapter": "Chapter IX",
            "section": "",
            "page_start": 56,
            "page_end": 56,
            "text": "Verify UNSC lists on a daily basis.",
        },
    ]
    chunks_path.write_text(
        "\n".join(json.dumps(c) for c in chunks) + "\n",
        encoding="utf-8",
    )
    cache_dir = tmp_path / "cache"
    return wiki_dir, chunks_path, cache_dir


def _fake_embed_texts(texts: list[str], model_name: str) -> list[list[float]]:
    """Deterministic keyword-based 6D mock embeddings."""
    _ = model_name
    out: list[list[float]] = []
    for t in texts:
        low = t.lower()
        vec = [
            1.0 if ("periodic" in low or "updation" in low or "high-risk" in low) else 0.0,
            1.0 if ("small account" in low or "credit cap" in low) else 0.0,
            1.0 if ("sanction" in low or "unsc" in low) else 0.0,
            1.0
            if (
                "ovd" in low
                or "beneficial owner" in low
                or "defined term" in low
                or "statutory definition" in low
            )
            else 0.0,
            1.0 if "shell bank" in low else 0.0,
            0.0,
        ]
        if all(v == 0.0 for v in vec):
            vec[5] = 1.0
        out.append(vec)
    return out


def test_load_wiki_pages_skips_meta_files(tmp_path: Path) -> None:
    wiki_dir, _, _ = _make_mock_wiki(tmp_path)
    pages = load_wiki_pages(wiki_dir)
    paths = [p["path"] for p in pages]
    assert "AGENTS.md" not in paths
    assert "index.md" not in paths
    assert "log.md" not in paths
    assert sorted(paths) == [
        "data/definitions.md",
        "topics/periodic-kyc.md",
        "topics/sanctions.md",
        "topics/small-accounts.md",
    ]
    periodic = next(p for p in pages if p["path"] == "topics/periodic-kyc.md")
    assert periodic["title"] == "Periodic Updation of KYC"
    assert periodic["type"] == "topic"
    assert periodic["sources"] == ["Para 42(1)"]
    assert "High-risk every 2 years" in periodic["body"]


def test_select_wiki_pages_top_k_and_disk_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wiki_dir, _, cache_dir = _make_mock_wiki(tmp_path)
    pages = load_wiki_pages(wiki_dir)

    embed_calls: list[list[str]] = []

    def tracking_embed(texts: list[str], model_name: str) -> list[list[float]]:
        embed_calls.append(list(texts))
        return _fake_embed_texts(texts, model_name)

    monkeypatch.setattr("chat.wiki_answerer._embed_texts", tracking_embed)

    selected = select_wiki_pages(
        "How often is periodic KYC updation required for high-risk customers?",
        pages=pages,
        k=2,
        cache_dir=cache_dir,
    )
    assert len(selected) == 2
    assert selected[0]["path"] == "topics/periodic-kyc.md"
    assert (cache_dir / "page_vectors.json").is_file()
    assert (cache_dir / "definition_vectors.json").is_file()
    assert len(embed_calls) == 3  # 1 query + 1 def rows + 1 normal pages

    # Second call should reuse disk cache for both pages and definition rows (only 1 call for query).
    embed_calls.clear()
    selected_again = select_wiki_pages(
        "UNSC sanctions screening frequency?",
        pages=pages,
        k=1,
        cache_dir=cache_dir,
    )
    assert len(selected_again) == 1
    assert selected_again[0]["path"] == "topics/sanctions.md"
    assert len(embed_calls) == 1


def test_definitions_row_lookup_never_includes_full_page_and_places_top3_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wiki_dir, chunks_path, cache_dir = _make_mock_wiki(tmp_path)
    pages = load_wiki_pages(wiki_dir)

    # Custom mock embeddings where 4 definition rows have distinct similarities:
    # row 0 (OVD): 0.95, row 1 (BO): 0.85, row 2 (Small Account): 0.60, row 3 (Shell Bank): 0.10 (below 0.35).
    def custom_embed(texts: list[str], model_name: str) -> list[list[float]]:
        _ = model_name
        vecs: list[list[float]] = []
        for t in texts:
            low = t.lower()
            if "query_bo_ovd" in low:
                vecs.append([1.0, 0.0])
            elif low.startswith("ovd\n"):
                vecs.append([0.95, 0.312])
            elif low.startswith("beneficial owner"):
                vecs.append([0.85, 0.527])
            elif low.startswith("small account\n"):
                vecs.append([0.60, 0.80])
            elif low.startswith("shell bank\n"):
                vecs.append([0.10, 0.995])
            else:
                vecs.append([0.70, 0.714])
        return vecs

    monkeypatch.setattr("chat.wiki_answerer._embed_texts", custom_embed)

    # Works for ANY question (not only "what is" questions).
    selected = select_wiki_pages(
        "query_bo_ovd ownership threshold for company",
        pages=pages,
        k=2,
        cache_dir=cache_dir,
    )
    # Definitions block is placed FIRST, followed by k=2 normal pages.
    assert len(selected) == 3
    assert selected[0]["path"] == DEFINITIONS_PAGE_PATH
    assert selected[0]["protected"] is True
    # Never includes the full definitions.md page body!
    assert "FULL_DEFINITIONS_SENTINEL_HEADER" not in selected[0]["body"]
    assert all(p["path"] != DEFINITIONS_PAGE_PATH for p in selected[1:])

    # Top-3 rows above 0.35 are included; Shell Bank (0.10 < 0.35) is dropped!
    defs_body = selected[0]["body"]
    assert "| OVD |" in defs_body
    assert "| Beneficial Owner (BO) |" in defs_body
    assert "| Small Account |" in defs_body
    assert "Shell Bank" not in defs_body
    assert "[Para 5(1)(xiv), pp. 8-9]" in defs_body
    assert "[Para 5(1)(iv), pp. 5-6]" in defs_body

    # Also verify retrieve_wiki_context (used by hybrid) gets the compact Definitions block first.
    ctx = retrieve_wiki_context(
        "query_bo_ovd ownership threshold for company",
        config=_test_config(rag_min_score=0.55, wiki_top_k=2),
        wiki_dir=wiki_dir,
        chunks_path=chunks_path,
        cache_dir=cache_dir,
    )
    assert ctx["coverage"] == "ok"
    assert ctx["chunks_used"][0]["wiki_page"] == DEFINITIONS_PAGE_PATH
    assert "FULL_DEFINITIONS_SENTINEL_HEADER" not in ctx["chunks_used"][0]["text"]
    assert "5(1)(xiv)" in ctx["chunks_used"][0]["para_paths"]
    assert "5(1)(iv)" in ctx["chunks_used"][0]["para_paths"]


def test_definitions_rows_below_min_score_are_dropped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wiki_dir, _, cache_dir = _make_mock_wiki(tmp_path)
    pages = load_wiki_pages(wiki_dir)

    # Query vector orthogonal to all definition rows -> all sims 0.0 < 0.35.
    def orthogonal_embed(texts: list[str], model_name: str) -> list[list[float]]:
        _ = model_name
        return [[0.0, 1.0] if "unmatched_query" in t.lower() else [1.0, 0.0] for t in texts]

    monkeypatch.setattr("chat.wiki_answerer._embed_texts", orthogonal_embed)

    defs_page = next(p for p in pages if p["path"] == DEFINITIONS_PAGE_PATH)
    assert len(parse_definition_rows(defs_page["body"])) == 4
    matched = select_definition_rows("unmatched_query", defs_page, cache_dir=cache_dir)
    assert matched == []

    selected = select_wiki_pages("unmatched_query", pages=pages, k=2, cache_dir=cache_dir)
    assert len(selected) == 2
    assert all(p["path"] != DEFINITIONS_PAGE_PATH for p in selected)


def test_budget_never_truncates_definitions_block() -> None:
    assert WIKI_CONTEXT_TOKEN_BUDGET == 2300
    defs_body = (
        "## Definitions\n\n"
        "| Term | Definition | Citation |\n"
        "| --- | --- | --- |\n"
        "| Beneficial Owner (BO) | Natural person with >10% ownership | [Para 5(1)(iv), pp. 5-6] |"
    )
    normal_body = "Long topic explanation. " * 250 + "\n\n## Sources\n\n- [Para 42(1), p. 42]"
    pages = [
        {"path": DEFINITIONS_PAGE_PATH, "title": "Definitions", "body": defs_body, "protected": True},
        {"path": "topics/periodic-kyc.md", "title": "Periodic KYC", "body": normal_body},
    ]

    budgeted = budget_wiki_pages(pages, token_budget=250)
    assert budgeted[0]["body"] == defs_body  # NEVER truncated
    assert "... [truncated]" not in budgeted[0]["body"]
    assert "... [truncated]" in budgeted[1]["body"]  # Normal page truncated instead
    assert "## Sources" in budgeted[1]["body"]


def test_budget_wiki_pages_truncates_lowest_ranked_first_and_keeps_sources() -> None:
    high_body = "Important high-ranked rule. " * 40 + "\n\n## Sources\n\n- [Para 42(1), p. 42]"
    low_body = "Verbose low-ranked detail. " * 250 + "\n\n## Sources\n\n- [Para 28(1), p. 36]"
    pages = [
        {"path": "topics/high.md", "title": "High", "body": high_body},
        {"path": "topics/low.md", "title": "Low", "body": low_body},
    ]

    budgeted = budget_wiki_pages(pages, token_budget=600)
    assert len(budgeted) == 2
    # High-ranked page stays intact; low-ranked page is truncated while keeping ## Sources.
    assert budgeted[0]["body"] == high_body
    assert "... [truncated]" in budgeted[1]["body"]
    assert "## Sources" in budgeted[1]["body"]
    assert "[Para 28(1), p. 36]" in budgeted[1]["body"]
    combined_prompt = _build_wiki_user_prompt("Test question?", budgeted)
    assert estimate_tokens(combined_prompt) <= 650


def test_wiki_answer_drops_invalid_citations_and_matches_rag_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wiki_dir, chunks_path, cache_dir = _make_mock_wiki(tmp_path)
    monkeypatch.setattr("chat.wiki_answerer._embed_texts", _fake_embed_texts)

    def fake_generate(**kwargs: Any) -> str:
        assert "<EXCERPTS_DATA>" in kwargs["user_prompt"]
        assert "</EXCERPTS_DATA>" in kwargs["user_prompt"]
        return json.dumps(
            {
                "answer": "High-risk KYC is updated every 2 years [Para 42(1), p. 42] and fake rule [Para 999(9), p. 99].",
                "cited_paras": ["Para 42(1)", "Para 999(9)"],
                "coverage": "full",
            }
        )

    monkeypatch.setattr("chat.wiki_answerer.generate", fake_generate)

    res = wiki_answer(
        "How often is periodic KYC updation required?",
        config=_test_config(),
        wiki_dir=wiki_dir,
        chunks_path=chunks_path,
        cache_dir=cache_dir,
    )

    expected_rag_keys = {
        "answer",
        "parts",
        "citations",
        "unverified_citations",
        "related_sections",
        "coverage",
        "supported",
        "reason",
        "chunks_used",
    }
    assert expected_rag_keys.issubset(set(res.keys()))
    assert "wiki_pages" in res
    assert res["coverage"] == "full"
    assert res["supported"] is True
    assert res["reason"] == "ok"
    assert res["citations"] == [{"para_path": "42(1)", "pages": "42"}]
    assert res["unverified_citations"] == ["999(9)"]
    assert len(res["chunks_used"]) == 1
    assert res["chunks_used"][0]["para_path"] == "42(1)"
    assert "topics/periodic-kyc.md" in res["wiki_pages"]


def test_rules_mode_dispatcher_routing_and_wiki_rag_fallback() -> None:
    calls: list[str] = []

    def fake_rag(question: str, **kwargs: Any) -> dict[str, Any]:
        calls.append("rag")
        return {
            "answer": "RAG answer [Para 42(1), p. 42].",
            "parts": [],
            "citations": [{"para_path": "42(1)", "pages": "42"}],
            "unverified_citations": [],
            "related_sections": [],
            "coverage": "full",
            "supported": True,
            "reason": "ok",
            "chunks_used": [],
        }

    def fake_wiki_ok(question: str, **kwargs: Any) -> dict[str, Any]:
        calls.append("wiki")
        return {
            "answer": "Wiki answer [Para 42(1), p. 42].",
            "parts": [],
            "citations": [{"para_path": "42(1)", "pages": "42"}],
            "unverified_citations": [],
            "related_sections": [],
            "coverage": "full",
            "supported": True,
            "reason": "ok",
            "chunks_used": [],
            "wiki_pages": ["topics/periodic-kyc.md"],
        }

    def fake_wiki_none(question: str, **kwargs: Any) -> dict[str, Any]:
        calls.append("wiki")
        return {
            "answer": "Not covered.",
            "parts": [],
            "citations": [],
            "unverified_citations": [],
            "related_sections": [],
            "coverage": "none",
            "supported": False,
            "reason": "llm_says_none",
            "chunks_used": [],
            "wiki_pages": ["topics/periodic-kyc.md"],
        }

    # Mode = rag
    calls.clear()
    r_rag = get_rules_answer(
        "Q?", config=_test_config(rules_mode="rag"), rag_fn=fake_rag, wiki_fn=fake_wiki_ok
    )
    assert calls == ["rag"]
    assert r_rag["reason"] == "ok"

    # Mode = wiki
    calls.clear()
    r_wiki = get_rules_answer(
        "Q?", config=_test_config(rules_mode="wiki"), rag_fn=fake_rag, wiki_fn=fake_wiki_ok
    )
    assert calls == ["wiki"]
    assert r_wiki["wiki_pages"] == ["topics/periodic-kyc.md"]

    # Mode = wiki_rag (wiki succeeds with valid citations -> no fallback)
    calls.clear()
    r_wr_ok = get_rules_answer(
        "Q?", config=_test_config(rules_mode="wiki_rag"), rag_fn=fake_rag, wiki_fn=fake_wiki_ok
    )
    assert calls == ["wiki"]
    assert r_wr_ok["reason"] == "ok"

    # Mode = wiki_rag (wiki coverage none -> falls back to rag with reason wiki_fallback_rag)
    calls.clear()
    r_wr_fb = get_rules_answer(
        "Q?", config=_test_config(rules_mode="wiki_rag"), rag_fn=fake_rag, wiki_fn=fake_wiki_none
    )
    assert calls == ["wiki", "rag"]
    assert r_wr_fb["reason"] == "wiki_fallback_rag"
    assert r_wr_fb["citations"] == [{"para_path": "42(1)", "pages": "42"}]

    # Mode = wiki_rag (wiki full but zero valid citations -> falls back to rag)
    def fake_wiki_zero_cites(question: str, **kwargs: Any) -> dict[str, Any]:
        calls.append("wiki")
        res = fake_wiki_ok(question, **kwargs)
        calls.pop()  # avoid double count
        res["citations"] = []
        return res

    calls.clear()
    r_wr_zero = get_rules_answer(
        "Q?",
        config=_test_config(rules_mode="wiki_rag"),
        rag_fn=fake_rag,
        wiki_fn=fake_wiki_zero_cites,
    )
    assert calls == ["wiki", "rag"]
    assert r_wr_zero["reason"] == "wiki_fallback_rag"


def test_token_breakdown_counts_wiki_pages_as_retrieved_chunks() -> None:
    pages = [
        {
            "path": "topics/periodic-kyc.md",
            "title": "Periodic Updation of KYC",
            "body": "High-risk customers must undergo periodic KYC updation every two years [Para 42(1), p. 42]. "
            * 10,
        }
    ]
    user_prompt = _build_wiki_user_prompt("How often is high-risk KYC updated?", pages)
    breakdown = analyze_prompt_tokens(WIKI_ANSWERER_SYSTEM_PROMPT, user_prompt)
    assert breakdown["call_type"] == "answer"
    assert breakdown["retrieved_chunks_tokens"] > 100
    assert breakdown["user_message_tokens"] > 0


def test_config_loads_rules_mode_and_wiki_top_k(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("LLM_MODEL", "gemini-2.5-flash")
    monkeypatch.setenv("GEMINI_API_KEY", "dummy")
    monkeypatch.setenv("DB_PATH", "data/nl2sql.db")
    monkeypatch.delenv("RULES_MODE", raising=False)
    monkeypatch.delenv("WIKI_TOP_K", raising=False)

    cfg_default = load_config(env_path=Path("/nonexistent/.env"))
    assert cfg_default.rules_mode == "wiki_rag"
    assert cfg_default.wiki_top_k == 3

    monkeypatch.setenv("RULES_MODE", "wiki_rag")
    monkeypatch.setenv("WIKI_TOP_K", "5")
    cfg_custom = load_config(env_path=Path("/nonexistent/.env"))
    assert cfg_custom.rules_mode == "wiki_rag"
    assert cfg_custom.wiki_top_k == 5

    monkeypatch.setenv("RULES_MODE", "invalid_mode")
    with pytest.raises(ValueError, match="RULES_MODE"):
        load_config(env_path=Path("/nonexistent/.env"))


def test_retrieve_wiki_context_zero_llm_and_min_score(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wiki_dir, chunks_path, cache_dir = _make_mock_wiki(tmp_path)
    monkeypatch.setattr("chat.wiki_answerer._embed_texts", _fake_embed_texts)

    def fail_if_llm_called(**kwargs: Any) -> str:
        raise AssertionError("retrieve_wiki_context must not call the LLM")

    monkeypatch.setattr("chat.wiki_answerer.generate", fail_if_llm_called)

    ctx = retrieve_wiki_context(
        "How often is periodic KYC updation required?",
        config=_test_config(rag_min_score=0.55, wiki_top_k=2),
        wiki_dir=wiki_dir,
        chunks_path=chunks_path,
        cache_dir=cache_dir,
    )
    assert ctx["coverage"] == "ok"
    assert set(ctx.keys()) >= {
        "coverage",
        "chunks_used",
        "retrieved",
        "related_sections",
        "no_coverage_answer",
    }
    assert len(ctx["chunks_used"]) == 2
    top_chunk = ctx["chunks_used"][0]
    assert top_chunk["wiki_page"] == "topics/periodic-kyc.md"
    assert top_chunk["para_paths"] == ["42(1)"]
    assert "High-risk every 2 years" in top_chunk["text"]

    # Below threshold -> coverage "none"
    low_ctx = retrieve_wiki_context(
        "Unrelated topic about space rockets",
        config=_test_config(rag_min_score=0.99, wiki_top_k=2),
        wiki_dir=wiki_dir,
        chunks_path=chunks_path,
        cache_dir=cache_dir,
    )
    assert low_ctx["coverage"] == "none"
    assert low_ctx["chunks_used"] == []


def test_hybrid_wiki_and_wiki_rag_make_same_llm_calls_as_rag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import pandas as pd

    from chat.hybrid import run_hybrid
    from pipeline.run import Result as PipelineResult

    wiki_dir, chunks_path, cache_dir = _make_mock_wiki(tmp_path)
    monkeypatch.setattr("chat.wiki_answerer._embed_texts", _fake_embed_texts)
    monkeypatch.setattr(
        "chat.hybrid.get_schema_text",
        lambda _db: "Table: customers\n  - RISK_CATEGORY (TEXT)\n  - LAST_KYC_UPDATE_DATE (TEXT)",
    )

    def fake_retrieve_excerpts(**kwargs: Any) -> dict[str, Any]:
        chunk = {
            "para_path": "42(1)",
            "pages": "42",
            "text": "High-risk customers every 2 years.",
            "dense_score": 0.9,
        }
        return {
            "coverage": "ok",
            "chunks_used": [chunk],
            "retrieved": [chunk],
            "related_sections": [],
            "no_coverage_answer": "",
        }

    monkeypatch.setattr("chat.hybrid.retrieve_excerpts", fake_retrieve_excerpts)
    monkeypatch.setattr(
        "chat.hybrid.retrieve_wiki_context",
        lambda question, sub_questions=None, config=None, chunks_path=chunks_path: retrieve_wiki_context(
            question=question,
            sub_questions=sub_questions,
            config=config,
            wiki_dir=wiki_dir,
            chunks_path=chunks_path,
            cache_dir=cache_dir,
        ),
    )

    extraction_json = json.dumps(
        {
            "coverage": "full",
            "rules": [
                {
                    "para_path": "42(1)",
                    "statement": "High-risk customers must update KYC every 2 years.",
                    "parameters": {"years": 2},
                }
            ],
            "data_question": "How many customers with RISK_CATEGORY H have LAST_KYC_UPDATE_DATE more than 2 years before today?",
            "assumptions": [],
            "missing_data": [],
        }
    )

    llm_calls: dict[str, int] = {}

    def fake_answer_question(q: str, config: Any = None) -> PipelineResult:
        return PipelineResult(
            question=q,
            sql="SELECT COUNT(*) AS cnt FROM customers",
            dataframe=pd.DataFrame({"cnt": [5]}),
            explanation="There are 5 overdue high-risk customers.",
            chart_spec=None,
            figure=None,
        )

    monkeypatch.setattr("chat.hybrid.answer_question", fake_answer_question)

    for mode in ("rag", "wiki", "wiki_rag"):
        count = 0

        def counting_generate(**kwargs: Any) -> str:
            nonlocal count
            count += 1
            return extraction_json

        monkeypatch.setattr("chat.hybrid.generate", counting_generate)
        monkeypatch.setattr("chat.wiki_answerer.generate", counting_generate)

        res = run_hybrid(
            "How many high-risk customers are overdue for periodic KYC updation?",
            config=_test_config(rules_mode=mode, rag_min_score=0.55, wiki_top_k=2),
            chunks_path=chunks_path,
        )
        assert res.coverage == "full"
        assert res.citations and res.citations[0]["para_path"] == "42(1)"
        llm_calls[mode] = count

    assert llm_calls["wiki"] == llm_calls["rag"] == 1
    assert llm_calls["wiki_rag"] == llm_calls["rag"] == 1


def test_hybrid_wiki_rag_falls_back_to_rag_excerpts_without_extra_llm(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import pandas as pd

    from chat.hybrid import run_hybrid
    from pipeline.run import Result as PipelineResult

    _, chunks_path, _ = _make_mock_wiki(tmp_path)
    monkeypatch.setattr(
        "chat.hybrid.get_schema_text",
        lambda _db: "Table: customers\n  - RISK_CATEGORY (TEXT)\n  - LAST_KYC_UPDATE_DATE (TEXT)",
    )

    rag_called = False

    def fake_wiki_none(**kwargs: Any) -> dict[str, Any]:
        return {
            "coverage": "none",
            "chunks_used": [],
            "retrieved": [],
            "related_sections": [],
            "no_coverage_answer": "Not covered.",
        }

    def fake_retrieve_excerpts(**kwargs: Any) -> dict[str, Any]:
        nonlocal rag_called
        rag_called = True
        chunk = {
            "para_path": "42(1)",
            "pages": "42",
            "text": "High-risk customers every 2 years.",
            "dense_score": 0.9,
        }
        return {
            "coverage": "ok",
            "chunks_used": [chunk],
            "retrieved": [chunk],
            "related_sections": [],
            "no_coverage_answer": "",
        }

    llm_count = 0

    def counting_generate(**kwargs: Any) -> str:
        nonlocal llm_count
        llm_count += 1
        return json.dumps(
            {
                "coverage": "full",
                "rules": [
                    {
                        "para_path": "42(1)",
                        "statement": "High-risk every 2 years.",
                        "parameters": {"years": 2},
                    }
                ],
                "data_question": "How many customers with RISK_CATEGORY H have LAST_KYC_UPDATE_DATE more than 2 years before today?",
                "assumptions": [],
                "missing_data": [],
            }
        )

    monkeypatch.setattr("chat.hybrid.retrieve_wiki_context", fake_wiki_none)
    monkeypatch.setattr("chat.hybrid.retrieve_excerpts", fake_retrieve_excerpts)
    monkeypatch.setattr("chat.hybrid.generate", counting_generate)
    monkeypatch.setattr("chat.wiki_answerer.generate", counting_generate)
    monkeypatch.setattr(
        "chat.hybrid.answer_question",
        lambda q, config=None: PipelineResult(
            question=q,
            sql="SELECT COUNT(*) AS cnt FROM customers",
            dataframe=pd.DataFrame({"cnt": [3]}),
            explanation="There are 3 overdue high-risk customers.",
            chart_spec=None,
            figure=None,
        ),
    )

    res = run_hybrid(
        "How many high-risk customers are overdue for periodic KYC?",
        config=_test_config(rules_mode="wiki_rag"),
        chunks_path=chunks_path,
    )
    assert rag_called is True
    assert llm_count == 1
    assert res.coverage == "full"
    assert res.citations and res.citations[0]["para_path"] == "42(1)"


def test_wiki_context_script_prints_selection_budget_and_prompt_without_llm(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from scripts.wiki_context import main as wiki_context_main

    wiki_dir, _, cache_dir = _make_mock_wiki(tmp_path)
    # Make small-accounts.md long enough to trigger truncation under a tight budget.
    (wiki_dir / "topics" / "small-accounts.md").write_text(
        "---\n"
        "title: Small Accounts\n"
        "type: topic\n"
        "summary: Simplified bank account limits and 12-month validity.\n"
        "sources:\n"
        "  - Para 28(1)\n"
        "related: []\n"
        "updated: 2026-12-21\n"
        "---\n\n"
        "# Small Accounts\n\n"
        + ("Annual credits capped at Rs 1 lakh [Para 28(1), p. 36]. " * 120)
        + "\n\n## Sources\n\n- [Para 28(1), p. 36] — Small account credit cap.\n",
        encoding="utf-8",
    )

    monkeypatch.setattr("chat.wiki_answerer._embed_texts", _fake_embed_texts)

    def fail_if_llm_called(**kwargs: Any) -> str:
        raise AssertionError("scripts/wiki_context.py must never call the LLM")

    monkeypatch.setattr("chat.wiki_answerer.generate", fail_if_llm_called)

    rc = wiki_context_main(
        [
            "What is OVD and small account credit cap?",
            "--k",
            "2",
            "--wiki",
            str(wiki_dir),
            "--cache",
            str(cache_dir),
            "--budget",
            "300",
        ]
    )
    assert rc == 0
    out = capsys.readouterr().out
    assert "=== Selected Pages (with similarity scores) ===" in out
    assert "data/definitions.md (Definitions)" in out
    assert "=== Selected Definition Rows" in out
    assert "OVD [Para 5(1)(xiv), pp. 8-9]" in out
    assert "=== Per-Page Token Counts & Truncation ===" in out
    assert "TRUNCATED at char" in out
    assert "=== Final User Prompt ===" in out
    assert "<EXCERPTS_DATA>" in out
    assert "Question: What is OVD and small account credit cap?" in out
