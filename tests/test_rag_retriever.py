"""Pytest suite for retrieval diversification and RRF merging."""

import pytest

from rag.retriever import diversify_results, reciprocal_rank_fusion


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

