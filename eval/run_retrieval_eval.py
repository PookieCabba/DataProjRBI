"""Retrieval ablation evaluation at k=8 with SUB-CLAUSE and TOP metrics (zero LLM calls)."""

import argparse
from dataclasses import replace
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import load_config
from rag.retriever import DEFAULT_CHUNKS_PATH, _load_chunks_cached, search, search_multi

QUESTIONS_PATH = Path("eval/rag_questions.json")
REPORT_PATH = Path("eval/retrieval_report.md")
_TOP_NUM_RE = re.compile(r"^(\d+)")


def _subclause_matches(retrieved_para: str, exp_para: str) -> bool:
    """True only if retrieved_para equals exp_para or is a descendant of it."""
    if retrieved_para == exp_para:
        return True
    return (
        retrieved_para.startswith(f"{exp_para}(")
        or retrieved_para.startswith(f"{exp_para}-")
        or retrieved_para.startswith(f"{exp_para}.")
    )


def _top_level(para_path: str) -> str:
    """Reduce para_path to its top-level paragraph number or Annex name."""
    if para_path.startswith("Annex-"):
        return para_path.split()[0]
    m = _TOP_NUM_RE.match(para_path)
    return m.group(1) if m else para_path


def _resolve_expected_targets(
    expected_paras: list[str], existing_paths: set[str]
) -> tuple[list[str], set[str]]:
    """Map each expected para to itself or its closest existing ancestor if unsplit."""
    if not existing_paths:
        return list(expected_paras), set()

    resolved: list[str] = []
    fallback_used: set[str] = set()
    for exp in expected_paras:
        if any(_subclause_matches(p, exp) for p in existing_paths):
            resolved.append(exp)
            continue
        ancestors = [p for p in existing_paths if _subclause_matches(exp, p)]
        if ancestors:
            closest = max(ancestors, key=len)
            resolved.append(closest)
            fallback_used.add(exp)
        else:
            resolved.append(exp)
    return resolved, fallback_used


def _sub_any(retrieved: list[str], expected: list[str]) -> bool:
    return any(_subclause_matches(rp, exp) for rp in retrieved for exp in expected)


def _sub_all(retrieved: list[str], expected: list[str]) -> bool:
    return all(any(_subclause_matches(rp, exp) for rp in retrieved) for exp in expected)


def _top_all(retrieved: list[str], expected: list[str]) -> bool:
    ret_top = {_top_level(rp) for rp in retrieved}
    exp_top = list(dict.fromkeys(_top_level(ep) for ep in expected))
    return all(et in ret_top for et in exp_top)


def _pct(hits: int, total: int) -> str:
    return f"{hits}/{total} ({(hits / total * 100) if total else 0:.0f}%)"


def _eval_config(
    questions: list[dict],
    cfg,
    hybrid: bool,
    cap: int,
    dense_weight: int,
    k: int = 8,
    multi: bool = False,
    existing_paths: set[str] | None = None,
) -> dict:
    buckets = {
        "original": {"sub_any": 0, "sub_all": 0, "top": 0, "n": 0},
        "paraphrase": {"sub_any": 0, "sub_all": 0, "top": 0, "n": 0},
        "short": {"sub_any": 0, "sub_all": 0, "top": 0, "n": 0},
    }
    misses: list[dict] = []

    for q in questions:
        q_set = q.get("set", "original")
        sub_qs = q.get("sub_questions") or []
        if multi and sub_qs:
            sub_cfg = replace(cfg, rag_hybrid=hybrid, rag_max_per_para=cap)
            results = search_multi(
                [q["question"]] + list(sub_qs),
                k=k,
                config=sub_cfg,
                max_per_para=cap,
            )
        else:
            results = search(
                q["question"],
                k=k,
                config=cfg,
                candidates=20,
                max_per_para=cap,
                hybrid=hybrid,
                rrf_dense_weight=dense_weight,
            )
        ret = [r["para_path"] for r in results]
        targets, _ = _resolve_expected_targets(q["expected_paras"], existing_paths or set())
        m_any = _sub_any(ret, targets)
        m_all = _sub_all(ret, targets)
        m_top = _top_all(ret, q["expected_paras"])

        b = buckets[q_set]
        b["n"] += 1
        b["sub_any"] += int(m_any)
        b["sub_all"] += int(m_all)
        b["top"] += int(m_top)

        if not m_any:
            misses.append(
                {
                    "id": q["id"],
                    "set": q_set,
                    "expected": q["expected_paras"],
                    "retrieved": ret,
                }
            )

    total_sub_any = sum(b["sub_any"] for b in buckets.values())
    total_top = sum(b["top"] for b in buckets.values())
    return {"buckets": buckets, "misses": misses, "score": total_sub_any * 10 + total_top}


def _eval_multi_comparison(
    multi_questions: list[dict], cfg, k: int = 8
) -> list[dict]:
    """Compare single-query vs search_multi ALL-TOP-LEVEL hit rate for dense cap=4 and hybrid cap=3."""
    configs = [
        ("dense (cap=4)", False, 4),
        ("hybrid (cap=3)", True, 3),
    ]
    rows: list[dict] = []
    for label, hybrid, cap in configs:
        sub_cfg = replace(cfg, rag_hybrid=hybrid, rag_max_per_para=cap)
        single_hits = 0
        multi_hits = 0
        helped: list[int] = []
        hurt: list[int] = []

        for q in multi_questions:
            s_res = search(
                q["question"],
                k=k,
                config=cfg,
                candidates=20,
                max_per_para=cap,
                hybrid=hybrid,
                rrf_dense_weight=1,
            )
            m_res = search_multi(
                [q["question"]] + list(q["sub_questions"]),
                k=k,
                config=sub_cfg,
                max_per_para=cap,
            )
            s_top = _top_all([r["para_path"] for r in s_res], q["expected_paras"])
            m_top = _top_all([r["para_path"] for r in m_res], q["expected_paras"])
            single_hits += int(s_top)
            multi_hits += int(m_top)
            if not s_top and m_top:
                helped.append(q["id"])
            elif s_top and not m_top:
                hurt.append(q["id"])

        rows.append(
            {
                "label": label,
                "n": len(multi_questions),
                "single_hits": single_hits,
                "multi_hits": multi_hits,
                "helped": helped,
                "hurt": hurt,
            }
        )
    return rows


def main() -> None:
    """Run k=8 ablation varying hybrid, max_per_para, and rrf_dense_weight."""
    parser = argparse.ArgumentParser(description="Run retrieval ablation evaluation.")
    parser.add_argument(
        "--multi",
        action="store_true",
        help="Use search_multi with sub_questions for multi-paragraph questions.",
    )
    args = parser.parse_args()

    cfg = load_config()
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    answerable = [q for q in questions if q.get("answerable", True)]
    existing_paths = {
        str(rec.get("para_path", ""))
        for rec in _load_chunks_cached(str(DEFAULT_CHUNKS_PATH))
        if rec.get("para_path")
    }
    all_fallback_paths: set[str] = set()
    for q in answerable:
        _, fb = _resolve_expected_targets(q["expected_paras"], existing_paths)
        all_fallback_paths.update(fb)
    print(
        f"Ancestor fallback needed for {len(all_fallback_paths)} expected path(s): "
        f"{sorted(all_fallback_paths)}"
    )

    grid: list[tuple[str, bool, int, int]] = []
    for cap in (2, 3, 4, 0):
        cap_label = "no cap" if cap == 0 else str(cap)
        grid.append((f"dense (cap={cap_label})", False, cap, 1))
    for wt in (1, 2):
        for cap in (2, 3, 4, 0):
            cap_label = "no cap" if cap == 0 else str(cap)
            grid.append((f"hybrid w={wt} (cap={cap_label})", True, cap, wt))

    rows: list[tuple[str, dict]] = []
    for label, hybrid, cap, wt in grid:
        res = _eval_config(
            answerable,
            cfg,
            hybrid=hybrid,
            cap=cap,
            dense_weight=wt,
            k=8,
            multi=args.multi,
            existing_paths=existing_paths,
        )
        rows.append((label, res))

    header = (
        "| Config (k=8) | Orig SUB-ANY / ALL / TOP | "
        "Para SUB-ANY / ALL / TOP | Short SUB-ANY / ALL / TOP |"
    )
    sep = "| --- | --- | --- | --- |"
    table_lines = [header, sep]
    for label, res in rows:
        o = res["buckets"]["original"]
        p = res["buckets"]["paraphrase"]
        s = res["buckets"]["short"]
        table_lines.append(
            f"| {label} | "
            f"{_pct(o['sub_any'], o['n'])} / {_pct(o['sub_all'], o['n'])} / {_pct(o['top'], o['n'])} | "
            f"{_pct(p['sub_any'], p['n'])} / {_pct(p['sub_all'], p['n'])} / {_pct(p['top'], p['n'])} | "
            f"{_pct(s['sub_any'], s['n'])} / {_pct(s['sub_all'], s['n'])} / {_pct(s['top'], s['n'])} |"
        )

    table_str = "\n".join(table_lines)
    print(table_str)

    best_label, best_res = max(rows, key=lambda x: x[1]["score"])
    print(f"\nBest config: {best_label}")
    print(f"SUB-CLAUSE ANY misses ({len(best_res['misses'])}):")
    for m in best_res["misses"]:
        print(f"  - Q{m['id']} ({m['set']}): expected={m['expected']} | retrieved={m['retrieved']}")

    report_lines = [
        "# Retrieval Ablation Report (k=8, SUB-CLAUSE & TOP)",
        "",
        f"- **Model**: `{cfg.embed_model}` | **Candidates**: `20` | **k**: `8`",
        "",
        table_str,
        "",
        f"## SUB-CLAUSE ANY Misses for Best Config: {best_label}",
    ]
    for m in best_res["misses"]:
        report_lines.append(
            f"- **Q{m['id']} ({m['set']})**: expected=`{m['expected']}` | retrieved=`{m['retrieved']}`"
        )

    multi_questions = [q for q in answerable if q.get("sub_questions")]
    multi_rows = _eval_multi_comparison(multi_questions, cfg, k=8)
    multi_lines = [
        "| Config (k=8, Multi-Para Only) | Single ALL-TOP-LEVEL | Multi ALL-TOP-LEVEL | Helped | Hurt |",
        "| --- | --- | --- | --- | --- |",
    ]
    for mr in multi_rows:
        helped_str = ", ".join(f"Q{qid}" for qid in mr["helped"]) or "(none)"
        hurt_str = ", ".join(f"Q{qid}" for qid in mr["hurt"]) or "(none)"
        multi_lines.append(
            f"| {mr['label']} | {_pct(mr['single_hits'], mr['n'])} | "
            f"{_pct(mr['multi_hits'], mr['n'])} | {helped_str} | {hurt_str} |"
        )
    multi_table_str = "\n".join(multi_lines)
    print(f"\n{multi_table_str}")

    report_lines.extend(["", "## Multi-Paragraph Questions: Single vs search_multi (k=8)", "", multi_table_str])
    REPORT_PATH.write_text("\n".join(report_lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
