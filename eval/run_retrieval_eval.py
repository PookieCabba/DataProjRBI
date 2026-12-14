"""Retrieval ablation evaluation at k=8 with SUB-CLAUSE and TOP metrics (zero LLM calls)."""

import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import load_config
from rag.retriever import search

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
) -> dict:
    buckets = {
        "original": {"sub_any": 0, "sub_all": 0, "top": 0, "n": 0},
        "paraphrase": {"sub_any": 0, "sub_all": 0, "top": 0, "n": 0},
        "short": {"sub_any": 0, "sub_all": 0, "top": 0, "n": 0},
    }
    misses: list[dict] = []

    for q in questions:
        q_set = q.get("set", "original")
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
        m_any = _sub_any(ret, q["expected_paras"])
        m_all = _sub_all(ret, q["expected_paras"])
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


def main() -> None:
    """Run k=8 ablation varying hybrid, max_per_para, and rrf_dense_weight."""
    cfg = load_config()
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    answerable = [q for q in questions if q.get("answerable", True)]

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
        res = _eval_config(answerable, cfg, hybrid=hybrid, cap=cap, dense_weight=wt, k=8)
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

    REPORT_PATH.write_text("\n".join(report_lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
