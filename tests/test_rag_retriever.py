"""Pytest suite for retrieval diversification and RRF merging."""

import pytest

from rag.retriever import diversify_results, expand_siblings, reciprocal_rank_fusion


def test_diversify_results_caps_per_para_and_keeps_para5_terms_separate() -> None:
    """Caps chunks per top-level paragraph while keeping Para 5 defined terms separate."""
    candidates = [
        {"para_path": "65(1)", "defined_term": "", "text": "65-1"},
        {"para_path": "65(2)", "defined_term": "", "text": "65-2"},
        {"para_path": "65(3)", "defined_term": "", "text": "65-3"},
        {"para_path": "5(1)(i)", "defined_term": "Aadhaar number", "text": "def1"},
        {"para_path": "5(1)(iv)", "defined_term": "Beneficial Owner (BO)", "text": "def2"},
        {"para_path": "5(1)(xiv)", "defined_term": "Officially Valid Document (OVD)", "text": "def3"},
        {"para_path": "42(1)", "defined_term": "", "text": "42-1"},
    ]

    selected = diversify_results(candidates, k=6, max_per_para=2)
    paths = [c["para_path"] for c in selected]

    assert "65(1)" in paths and "65(2)" in paths
    assert "65(3)" not in paths
    assert "5(1)(i)" in paths and "5(1)(iv)" in paths and "5(1)(xiv)" in paths
    assert "42(1)" in paths


def test_reciprocal_rank_fusion_merges_fake_rankings() -> None:
    """RRF boosts chunks appearing in both dense and BM25 rankings."""
    dense = [
        {"para_path": "42(1)", "pages": "42", "text": "A", "score": 0.9},
        {"para_path": "23", "pages": "26", "text": "B", "score": 0.8},
    ]
    bm25 = [
        {"para_path": "23", "pages": "26", "text": "B", "score": 12.0},
        {"para_path": "65(10)", "pages": "62", "text": "C", "score": 9.0},
    ]

    merged = reciprocal_rank_fusion(dense, bm25, rrf_k=60)
    assert merged[0]["para_path"] == "23"
    expected_23 = round((1.0 / 62.0) + (1.0 / 61.0), 6)
    assert merged[0]["score"] == pytest.approx(expected_23)
    assert [m["para_path"] for m in merged] == ["23", "42(1)", "65(10)"]


def test_expand_siblings_order_and_metadata() -> None:
    """Expands remaining same-level siblings in para_path order with expanded=True and dense_score=None."""
    selected = [
        {"para_path": "44(1)", "pages": "47", "text": "one", "dense_score": 0.8},
        {"para_path": "44(4)", "pages": "47", "text": "four", "dense_score": 0.78},
        {"para_path": "44(5)", "pages": "47", "text": "five", "dense_score": 0.76},
        {"para_path": "44(6)", "pages": "47", "text": "six", "dense_score": 0.75},
    ]
    all_records = [
        {"para_path": "44(1)", "page_start": 47, "page_end": 47, "text": "one"},
        {"para_path": "44(3)", "page_start": 47, "page_end": 47, "text": "three"},
        {"para_path": "44(2)", "page_start": 47, "page_end": 47, "text": "two"},
        {"para_path": "44(4)", "page_start": 47, "page_end": 47, "text": "four"},
        {"para_path": "44(5)", "page_start": 47, "page_end": 47, "text": "five"},
        {"para_path": "44(6)", "page_start": 47, "page_end": 47, "text": "six"},
    ]

    result = expand_siblings(selected, all_records, max_words_per_para=450, max_total_words=1000)
    assert [r["para_path"] for r in result] == ["44(1)", "44(4)", "44(5)", "44(6)", "44(2)", "44(3)"]
    assert result[4]["expanded"] is True
    assert result[4]["dense_score"] is None
    assert result[5]["expanded"] is True


def test_expand_siblings_respects_word_budgets() -> None:
    """Per-paragraph and total word budgets cap sibling expansion."""
    selected = [
        {"para_path": "44(1)", "pages": "47", "text": "a", "dense_score": 0.8},
        {"para_path": "44(4)", "pages": "47", "text": "b", "dense_score": 0.79},
        {"para_path": "44(5)", "pages": "47", "text": "c", "dense_score": 0.78},
    ]
    all_records = [
        {"para_path": "44(2)", "page_start": 47, "page_end": 47, "text": " ".join(["w"] * 6)},
        {"para_path": "44(3)", "page_start": 47, "page_end": 47, "text": " ".join(["w"] * 6)},
    ]

    # Per-para cap allows 44(2) (6 words) but blocks 44(3) (12 > 10)
    res_per_para = expand_siblings(selected, all_records, max_words_per_para=10, max_total_words=1000)
    assert [r["para_path"] for r in res_per_para] == ["44(1)", "44(4)", "44(5)", "44(2)"]

    # Total cap of 5 blocks both 6-word siblings
    res_total = expand_siblings(selected, all_records, max_words_per_para=450, max_total_words=5)
    assert [r["para_path"] for r in res_total] == ["44(1)", "44(4)", "44(5)"]


def test_expand_siblings_skips_para5_annex_and_off_switch() -> None:
    """Para 5 definitions, Annexes, and enabled=False are never expanded."""
    selected = [
        {"para_path": "5(1)(i)", "pages": "5", "text": "def1", "dense_score": 0.8},
        {"para_path": "5(1)(ii)", "pages": "5", "text": "def2", "dense_score": 0.79},
        {"para_path": "5(1)(iii)", "pages": "5", "text": "def3", "dense_score": 0.78},
        {"para_path": "Annex-I 5.1(i)", "pages": "79", "text": "a1", "dense_score": 0.77},
        {"para_path": "Annex-I 5.1(ii)", "pages": "79", "text": "a2", "dense_score": 0.76},
        {"para_path": "Annex-I 5.1(iii)", "pages": "79", "text": "a3", "dense_score": 0.75},
    ]
    all_records = selected + [
        {"para_path": "5(1)(iv)", "page_start": 5, "page_end": 5, "text": "def4"},
        {"para_path": "Annex-I 5.1(iv)", "page_start": 80, "page_end": 80, "text": "a4"},
    ]

    res = expand_siblings(selected, all_records, enabled=True)
    assert len(res) == len(selected)

    # Also test enabled=False on expandable para 44
    exp_selected = [
        {"para_path": "44(1)", "pages": "47", "text": "one", "dense_score": 0.8},
        {"para_path": "44(4)", "pages": "47", "text": "four", "dense_score": 0.78},
        {"para_path": "44(5)", "pages": "47", "text": "five", "dense_score": 0.76},
    ]
    exp_all = exp_selected + [
        {"para_path": "44(2)", "page_start": 47, "page_end": 47, "text": "two"},
    ]
    res_off = expand_siblings(exp_selected, exp_all, enabled=False)
    assert [r["para_path"] for r in res_off] == ["44(1)", "44(4)", "44(5)"]


def test_expand_siblings_score_gating() -> None:
    """Paragraph at 0.66-0.68 is NOT expanded when best is 0.83; Para 44 at 0.82-0.84 IS."""
    selected = [
        {"para_path": "44(1)", "pages": "47", "text": "p44-1", "dense_score": 0.84},
        {"para_path": "44(4)", "pages": "47", "text": "p44-4", "dense_score": 0.83},
        {"para_path": "44(5)", "pages": "47", "text": "p44-5", "dense_score": 0.82},
        {"para_path": "44(6)", "pages": "47", "text": "p44-6", "dense_score": 0.82},
        {"para_path": "25(1)", "pages": "30", "text": "p25-1", "dense_score": 0.68},
        {"para_path": "25(2)", "pages": "30", "text": "p25-2", "dense_score": 0.67},
        {"para_path": "25(3)", "pages": "30", "text": "p25-3", "dense_score": 0.66},
    ]
    all_records = [
        {"para_path": "44(2)", "page_start": 47, "page_end": 47, "text": "p44-2"},
        {"para_path": "44(3)", "page_start": 47, "page_end": 47, "text": "p44-3"},
        {"para_path": "25(4)", "page_start": 31, "page_end": 31, "text": "p25-4"},
    ]

    result = expand_siblings(selected, all_records, min_score=0.75, max_gap_from_best=0.08)
    paths = [r["para_path"] for r in result]
    assert "44(2)" in paths and "44(3)" in paths
    assert "25(4)" not in paths


def test_search_multi_round_robin_dedup_and_cap(monkeypatch) -> None:
    """search_multi merges round-robin, deduplicates by id, and applies max_per_para cap."""
    from config import Config
    from pathlib import Path
    from rag.retriever import search_multi

    fake_rankings = {
        "q1": [
            {"id": "c1", "para_path": "42(1)", "pages": "42", "text": "t1", "dense_score": 0.9},
            {"id": "c2", "para_path": "42(2)", "pages": "42", "text": "t2", "dense_score": 0.85},
            {"id": "c3", "para_path": "42(3)", "pages": "43", "text": "t3", "dense_score": 0.8},
        ],
        "q2": [
            {"id": "c2", "para_path": "42(2)", "pages": "42", "text": "t2", "dense_score": 0.88},
            {"id": "c4", "para_path": "65(2)", "pages": "65", "text": "t4", "dense_score": 0.84},
            {"id": "c5", "para_path": "23(1)", "pages": "25", "text": "t5", "dense_score": 0.79},
        ],
    }

    captured_ks: list[int] = []

    def fake_search(q: str, k: int | None = None, config: Config | None = None) -> list[dict]:
        captured_ks.append(k or 0)
        return fake_rankings[q]

    monkeypatch.setattr("rag.retriever.search", fake_search)

    cfg = Config(
        gemini_api_key="k",
        llm_provider="gemini",
        llm_model="m",
        db_path=Path("data/nl2sql.db"),
        max_rows=500,
        query_timeout_seconds=10,
        rag_top_k=8,
        rag_max_per_para=2,
    )

    res = search_multi(["q1", "q2"], config=cfg)
    assert captured_ks == [10, 10]
    # Round-robin order: c1 (q1[0]), c2 (q2[0]), c2 (q1[1] dup), c4 (q2[1]), c3 (q1[2] capped by max_per_para=2 for 42), c5 (q2[2])
    assert [r["id"] for r in res] == ["c1", "c2", "c4", "c5"]


def test_rrf_uses_chunk_id_and_caps_fused_score() -> None:
    """Hits with same para_path/pages/text[:60] but different ids stay separate and score <= max."""
    from rag.retriever import reciprocal_rank_fusion

    shared_text = "A" * 70
    dense_hits = [
        {"id": "c1", "para_path": "42(1)", "pages": "42", "text": shared_text + "1", "dense_score": 0.9},
        {"id": "c2", "para_path": "42(1)", "pages": "42", "text": shared_text + "2", "dense_score": 0.85},
        {"id": "c3", "para_path": "42(1)", "pages": "42", "text": shared_text + "3", "dense_score": 0.8},
    ]
    bm25_hits = [
        {"id": "c3", "para_path": "42(1)", "pages": "42", "text": shared_text + "3"},
        {"id": "c1", "para_path": "42(1)", "pages": "42", "text": shared_text + "1"},
        {"id": "c2", "para_path": "42(1)", "pages": "42", "text": shared_text + "2"},
    ]

    rrf_k = 60
    dense_weight = 2
    max_possible = (dense_weight + 1) / (rrf_k + 1)
    merged = reciprocal_rank_fusion(dense_hits, bm25_hits, rrf_k=rrf_k, dense_weight=dense_weight)

    assert len(merged) == 3
    assert {r["id"] for r in merged} == {"c1", "c2", "c3"}
    assert all(r["fused_score"] <= max_possible + 1e-6 for r in merged)

