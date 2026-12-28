"""Compare the RULES_MODE values (rag, wiki, notebook and others) on eval/rag_questions.json.

Usage:
    venv/bin/python eval/run_rules_compare.py --modes rag,wiki --limit 5 --budget 10
    venv/bin/python eval/run_rules_compare.py --ids 1,5,9 --llm-cache eval/bank/llm_cache.sqlite
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import csv
from dataclasses import replace
from datetime import datetime, timezone
import functools
import json
from pathlib import Path
import re
import statistics
import sys
import time
from typing import Any, Callable, Iterator

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chat.context import estimate_tokens
import chat.agent as agent_mod
import chat.notebook_answerer as notebook_answerer_mod
import chat.wiki_answerer as wiki_answerer_mod
from chat.wiki_answerer import get_rules_answer
from config import NOTEBOOK_MODES, Config, load_config
from eval.run_bank_eval import BudgetExhaustedError, CacheMissInRescoreError, DiskLLMCache
import llm.client as llm_client_mod
import rag.answerer as rag_answerer_mod

DEFAULT_QUESTIONS_PATH = ROOT / "eval" / "rag_questions.json"
DEFAULT_REPORT_PATH = ROOT / "eval" / "rules_compare_report.md"
DEFAULT_CSV_PATH = ROOT / "eval" / "rules_compare.csv"
DEFAULT_CHUNKS_PATH = ROOT / "data" / "circular" / "chunks.jsonl"
VALID_MODES: tuple[str, ...] = ("rag", "wiki", "wiki_rag", *NOTEBOOK_MODES)
STOP_REASONS: frozenset[str] = frozenset({"rate_limited", "config_error"})

_PARA_PREFIX_RE = re.compile(r"^(?:paragraphs?|paras?)\.?\s+", re.IGNORECASE)
_NOT_COVERED_PHRASES: tuple[str, ...] = (
    "not covered",
    "do not cover",
    "does not cover",
    "do not specify",
    "does not specify",
    "not specified",
    "do not give a direct answer",
    "not mentioned",
    "not answered",
    "no pages available",
)


def normalize_para(raw: str) -> str:
    """Normalize a Para citation string by stripping leading 'Para ' prefix and brackets."""
    cleaned = str(raw).strip().strip("[]").strip()
    return _PARA_PREFIX_RE.sub("", cleaned).strip()


def para_prefix_matches(expected: str, cited: str) -> bool:
    """Return True if ``cited`` equals or is nested under ``expected`` (e.g. '44' matches '44(1)')."""
    exp = normalize_para(expected)
    cit = normalize_para(cited)
    if not exp or not cit:
        return False
    if cit == exp:
        return True
    return cit.startswith((f"{exp}(", f"{exp}.", f"{exp}-", f"{exp} "))


def load_chunk_para_paths(chunks_path: Path = DEFAULT_CHUNKS_PATH) -> set[str]:
    """Load all valid ``para_path`` values from ``chunks.jsonl``."""
    if not chunks_path.exists():
        return set()
    paths: set[str] = set()
    with chunks_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            rec = json.loads(line)
            para_path = normalize_para(str(rec.get("para_path") or ""))
            if para_path:
                paths.add(para_path)
    return paths


def normalize_expected_para_to_chunk(expected: str, valid_chunk_paras: set[str]) -> str:
    """Map an expected para to the longest chunk para_path that equals or prefix-contains it."""
    exp = normalize_para(expected)
    if not exp or not valid_chunk_paras or exp in valid_chunk_paras:
        return exp
    parents = [p for p in valid_chunk_paras if para_prefix_matches(p, exp)]
    if parents:
        return max(parents, key=len)
    return exp


def normalize_expected_paras(
    expected_paras: list[str],
    valid_chunk_paras: set[str],
) -> list[str]:
    """Normalise each expected para to its containing chunk and de-duplicate preserving order."""
    seen: set[str] = set()
    out: list[str] = []
    for raw in expected_paras:
        norm = normalize_expected_para_to_chunk(raw, valid_chunk_paras)
        if norm and norm not in seen:
            seen.add(norm)
            out.append(norm)
    return out


def score_para_recall_precision(
    expected_paras: list[str],
    cited_paras: list[str],
    valid_chunk_paras: set[str] | None = None,
) -> tuple[float | None, float | None]:
    """Compute (recall, precision) with prefix matching; returns (None, None) when expected_paras is empty."""
    if valid_chunk_paras:
        norm_expected = normalize_expected_paras(expected_paras, valid_chunk_paras)
    else:
        norm_expected = [normalize_para(p) for p in expected_paras if normalize_para(p)]
    norm_cited = [normalize_para(p) for p in cited_paras if normalize_para(p)]

    if not norm_expected:
        return None, None

    matched_expected = sum(
        1 for exp in norm_expected if any(para_prefix_matches(exp, cit) for cit in norm_cited)
    )
    recall = matched_expected / len(norm_expected)

    if not norm_cited:
        precision = 0.0
    else:
        matched_cited = sum(
            1 for cit in norm_cited if any(para_prefix_matches(exp, cit) for exp in norm_expected)
        )
        precision = matched_cited / len(norm_cited)

    return recall, precision


def score_unanswerable(
    answerable: bool,
    coverage: str,
    answer_text: str,
) -> bool | None:
    """Return pass/fail for answerable=False questions, or None for answerable=True."""
    if answerable:
        return None
    if str(coverage).strip().lower() == "none":
        return True
    lower_ans = str(answer_text or "").lower()
    return any(phrase in lower_ans for phrase in _NOT_COVERED_PHRASES)


class RulesEvalTracker:
    """Tracks live LLM calls, cache hits, token usage, delay, and --budget enforcement."""

    def __init__(
        self,
        budget: int | None = None,
        cache: DiskLLMCache | None = None,
        delay_seconds: float = 0.0,
        cache_only: bool = False,
    ) -> None:
        self.budget = budget
        self.cache = cache
        self.delay_seconds = max(0.0, float(delay_seconds))
        self.cache_only = cache_only
        self.live_calls = 0
        self.cache_hits = 0
        self.skipped_uncached = 0
        self.budget_exhausted = False
        self.rescore_missed = False
        self.stop_reason = ""

        # Per-question counters reset before each item.
        self.item_live_calls = 0
        self.item_cache_hits = 0
        self.item_prompt_tokens = 0
        self.item_completion_tokens = 0

    def reset_item(self) -> None:
        self.item_live_calls = 0
        self.item_cache_hits = 0
        self.item_prompt_tokens = 0
        self.item_completion_tokens = 0
        self.rescore_missed = False


@contextmanager
def patch_rules_llm(tracker: RulesEvalTracker) -> Iterator[None]:
    """Intercept llm.client.generate in every module that uses it, and NotebookLM calls."""
    orig_generate = llm_client_mod.generate
    modules = (llm_client_mod, rag_answerer_mod, wiki_answerer_mod, agent_mod)
    saved = [(mod, getattr(mod, "generate")) for mod in modules]

    def wrapped_generate(
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        config: Config | None = None,
        *args: Any,
        **kwargs: Any,
    ) -> str:
        cfg = config or load_config()
        cache_key = DiskLLMCache.make_key(
            cfg.llm_provider, cfg.llm_model, system_prompt, user_prompt
        )
        if tracker.cache is not None:
            cached_reply = tracker.cache.get(cache_key)
            if cached_reply is not None:
                tracker.cache_hits += 1
                tracker.item_cache_hits += 1
                p_tok = estimate_tokens(system_prompt) + estimate_tokens(user_prompt)
                c_tok = estimate_tokens(cached_reply)
                tracker.item_prompt_tokens += p_tok
                tracker.item_completion_tokens += c_tok
                return cached_reply

        if tracker.cache_only:
            tracker.rescore_missed = True
            raise CacheMissInRescoreError("Prompt not found in LLM cache during --rescore.")

        if tracker.budget is not None and tracker.live_calls >= tracker.budget:
            tracker.budget_exhausted = True
            raise BudgetExhaustedError(
                f"Stopped before exceeding --budget {tracker.budget} live LLM calls."
            )

        if tracker.delay_seconds > 0 and tracker.live_calls > 0:
            time.sleep(tracker.delay_seconds)

        tracker.live_calls += 1
        tracker.item_live_calls += 1
        reply = orig_generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            config=cfg,
            *args,
            **kwargs,
        )
        usage = llm_client_mod.get_last_usage()
        if isinstance(usage, dict) and usage.get("prompt_tokens") is not None:
            p_tok = int(usage.get("prompt_tokens") or 0)
            c_tok = int(usage.get("completion_tokens") or 0)
        else:
            p_tok = estimate_tokens(system_prompt) + estimate_tokens(user_prompt)
            c_tok = estimate_tokens(reply)
        tracker.item_prompt_tokens += p_tok
        tracker.item_completion_tokens += c_tok

        if tracker.cache is not None:
            tracker.cache.set(cache_key, cfg.llm_provider, cfg.llm_model, reply)
        return reply

    # The command line and the MCP server reach the same notebook, so they share saved replies.
    notebook_fns = {
        name: getattr(notebook_answerer_mod, name) for name in ("ask_notebook", "ask_notebook_mcp")
    }

    def ask_with_cache(orig_ask: Callable[[str, Config], str], prompt: str, config: Config) -> str:
        cache_key = DiskLLMCache.make_key("notebooklm", config.notebook_id, "", prompt)
        if tracker.cache is not None:
            cached_reply = tracker.cache.get(cache_key)
            if cached_reply is not None:
                tracker.cache_hits += 1
                tracker.item_cache_hits += 1
                return cached_reply

        if tracker.cache_only:
            tracker.rescore_missed = True
            raise CacheMissInRescoreError("Question not found in cache during --rescore.")

        if tracker.budget is not None and tracker.live_calls >= tracker.budget:
            tracker.budget_exhausted = True
            raise BudgetExhaustedError(
                f"Stopped before exceeding --budget {tracker.budget} live LLM calls."
            )

        if tracker.delay_seconds > 0 and tracker.live_calls > 0:
            time.sleep(tracker.delay_seconds)

        tracker.live_calls += 1
        tracker.item_live_calls += 1
        try:
            reply = orig_ask(prompt, config)
        except notebook_answerer_mod.NotebookError as exc:
            if exc.reason in STOP_REASONS:  # Every later question would fail the same way.
                tracker.budget_exhausted = True
                tracker.stop_reason = f"NotebookLM stopped answering ({exc})"
            raise
        if tracker.cache is not None:
            tracker.cache.set(cache_key, "notebooklm", config.notebook_id, reply)
        return reply

    for mod in modules:
        setattr(mod, "generate", wrapped_generate)
    for name, orig_fn in notebook_fns.items():
        setattr(notebook_answerer_mod, name, functools.partial(ask_with_cache, orig_fn))
    try:
        yield
    finally:
        for name, orig_fn in notebook_fns.items():
            setattr(notebook_answerer_mod, name, orig_fn)
        for mod, orig_fn in saved:
            setattr(mod, "generate", orig_fn)


def load_questions(
    questions_path: Path = DEFAULT_QUESTIONS_PATH,
    ids: list[int] | None = None,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Load and optionally filter questions from ``eval/rag_questions.json``."""
    raw = json.loads(questions_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError(f"Expected JSON array in {questions_path}")

    questions = list(raw)
    if ids:
        id_set = set(ids)
        questions = [q for q in questions if int(q.get("id", -1)) in id_set]
    if limit is not None and limit >= 0:
        questions = questions[:limit]
    return questions


def parse_modes(raw_modes: str) -> list[str]:
    """Parse comma-separated --modes flag and validate allowed mode names."""
    modes = [m.strip().lower() for m in raw_modes.split(",") if m.strip()]
    if not modes:
        raise ValueError(f"--modes must specify at least one of: {', '.join(VALID_MODES)}.")
    invalid = [m for m in modes if m not in VALID_MODES]
    if invalid:
        raise ValueError(
            f"Unsupported mode(s): {', '.join(invalid)}. Allowed: {', '.join(VALID_MODES)}."
        )
    # Deduplicate preserving order.
    deduped: list[str] = []
    for m in modes:
        if m not in deduped:
            deduped.append(m)
    return deduped


def summarize_by_mode(rows: list[dict[str, Any]], modes: list[str]) -> list[dict[str, Any]]:
    """Compute summary metrics per mode."""
    summaries: list[dict[str, Any]] = []
    for mode in modes:
        m_rows = [r for r in rows if r["mode"] == mode]
        recalls = [r["para_recall"] for r in m_rows if r["para_recall"] is not None]
        precisions = [r["para_precision"] for r in m_rows if r["para_precision"] is not None]
        unans = [r["unanswerable_pass"] for r in m_rows if r["unanswerable_pass"] is not None]
        prompt_toks = [r["prompt_tokens"] for r in m_rows]
        latencies = [r["latency_ms"] for r in m_rows]
        live_calls = sum(int(r["live_calls"]) for r in m_rows)
        cache_hits = sum(int(r["cache_hits"]) for r in m_rows)
        invalid_dropped = sum(int(r["invalid_citations_dropped"]) for r in m_rows)
        empty_replies = sum(1 for r in m_rows if r.get("reason") == "empty_response")

        summaries.append(
            {
                "mode": mode,
                "evaluated": len(m_rows),
                "avg_recall": (sum(recalls) / len(recalls)) if recalls else None,
                "avg_precision": (sum(precisions) / len(precisions)) if precisions else None,
                "unanswerable_pass_rate": (
                    sum(1 for u in unans if u) / len(unans)
                )
                if unans
                else None,
                "unanswerable_passed": sum(1 for u in unans if u),
                "unanswerable_total": len(unans),
                "avg_prompt_tokens": (sum(prompt_toks) / len(prompt_toks)) if prompt_toks else 0.0,
                "p50_latency_ms": statistics.median(latencies) if latencies else 0.0,
                "live_calls": live_calls,
                "cache_hits": cache_hits,
                "total_llm_calls": live_calls + cache_hits,
                "invalid_citations_dropped": invalid_dropped,
                "empty_replies": empty_replies,
            }
        )
    return summaries


def _fmt_pct(val: float | None) -> str:
    return "N/A" if val is None else f"{val * 100:.1f}%"


def _fmt_float(val: float | None) -> str:
    return "N/A" if val is None else f"{val:.2f}"


def render_summary_table(summaries: list[dict[str, Any]]) -> str:
    """Render the Markdown summary table per mode."""
    lines = [
        "| Mode | Questions | Avg Recall | Avg Precision | Unanswerable Pass | Avg Prompt Tokens | P50 Latency (ms) | LLM Calls (live / cache) | Invalid Cites Dropped | Empty Replies |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for s in summaries:
        unans_str = (
            f"{s['unanswerable_passed']}/{s['unanswerable_total']} ({_fmt_pct(s['unanswerable_pass_rate'])})"
            if s["unanswerable_total"] > 0
            else "N/A"
        )
        # NotebookLM does not report its token use.
        tokens_str = "n/a" if s["mode"] in ("notebook", "notebook_orchestrator") else f"{s['avg_prompt_tokens']:.1f}"
        lines.append(
            f"| `{s['mode']}` | {s['evaluated']} | {_fmt_pct(s['avg_recall'])} | "
            f"{_fmt_pct(s['avg_precision'])} | {unans_str} | "
            f"{tokens_str} | {s['p50_latency_ms']:.1f} | "
            f"{s['total_llm_calls']} ({s['live_calls']} / {s['cache_hits']}) | "
            f"{s['invalid_citations_dropped']} | {s['empty_replies']} |"
        )
    return "\n".join(lines)


def render_report(
    rows: list[dict[str, Any]],
    questions: list[dict[str, Any]],
    modes: list[str],
    tracker: RulesEvalTracker,
    partial: bool = False,
) -> str:
    """Render the full Markdown comparison report."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    summaries = summarize_by_mode(rows, modes)

    lines: list[str] = [
        "# Rules Mode Comparison Report",
        "",
        f"- **Generated:** {now}",
        f"- **Modes:** {', '.join(f'`{m}`' for m in modes)}",
        f"- **Questions planned:** {len(questions)}",
        f"- **Live LLM calls:** {tracker.live_calls} | **Cache hits:** {tracker.cache_hits}",
    ]
    if tracker.cache_only:
        lines.append(
            f"- **Mode:** `--rescore` (cache-only; skipped {tracker.skipped_uncached} uncached item(s))"
        )
    if partial:
        why = tracker.stop_reason or (
            f"stopped cleanly before exceeding `--budget {tracker.budget}` live LLM calls"
        )
        lines.append(f"- **Status:** PARTIAL REPORT — {why}.")
    lines.extend(["", "## Summary by Mode", "", render_summary_table(summaries), ""])

    # Per-question side-by-side table
    by_q: dict[int, dict[str, dict[str, Any]]] = {}
    for r in rows:
        by_q.setdefault(int(r["id"]), {})[r["mode"]] = r

    lines.append("## Per-Question Comparison")
    lines.append("")
    header_cols = ["ID", "Question", "Ans", "Expected Paras", "Normalised Expected"]
    for m in modes:
        header_cols.extend([f"{m} Recall", f"{m} Prec", f"{m} Cov", f"{m} Tok"])
    lines.append("| " + " | ".join(header_cols) + " |")
    lines.append("| " + " | ".join(["---"] * len(header_cols)) + " |")

    disagreements: list[tuple[dict[str, Any], dict[str, dict[str, Any]], float]] = []

    for q in questions:
        qid = int(q["id"])
        q_modes = by_q.get(qid, {})
        if not q_modes:
            continue
        q_short = str(q["question"]).replace("|", "\\|")
        if len(q_short) > 70:
            q_short = q_short[:67] + "..."
        exp_str = ", ".join(q.get("expected_paras") or []) or "—"
        first_rec = next(iter(q_modes.values()))
        norm_exp_str = ", ".join(first_rec.get("normalized_expected_paras") or []) or "—"
        ans_flag = "Y" if q.get("answerable", True) else "N"
        row_cells = [str(qid), q_short, ans_flag, exp_str, norm_exp_str]
        recalls_for_q: list[float] = []
        for m in modes:
            rec = q_modes.get(m)
            if rec is None:
                row_cells.extend(["—", "—", "—", "—"])
            else:
                if rec["para_recall"] is not None:
                    recalls_for_q.append(float(rec["para_recall"]))
                row_cells.extend(
                    [
                        _fmt_float(rec["para_recall"]),
                        _fmt_float(rec["para_precision"]),
                        str(rec["coverage"]),
                        str(rec["prompt_tokens"]),
                    ]
                )
        lines.append("| " + " | ".join(row_cells) + " |")

        if len(recalls_for_q) >= 2:
            diff = max(recalls_for_q) - min(recalls_for_q)
            if diff >= 0.5:
                disagreements.append((q, q_modes, diff))

    lines.append("")
    lines.append("## Disagreements (Recall Delta >= 0.5)")
    lines.append("")
    if not disagreements:
        lines.append("_No questions had a recall disagreement of 0.5 or more across modes._")
    else:
        for q, q_modes, diff in disagreements:
            lines.append(f"### Q{q['id']} (recall delta: {diff:.2f})")
            lines.append("")
            lines.append(f"**Question:** {q['question']}")
            lines.append(f"**Expected Paras:** {', '.join(q.get('expected_paras') or []) or 'None'}")
            first_rec = next(iter(q_modes.values()))
            lines.append(
                f"**Normalised Expected Paras:** {', '.join(first_rec.get('normalized_expected_paras') or []) or 'None'}"
            )
            lines.append("")
            for m in modes:
                rec = q_modes.get(m)
                if rec is None:
                    continue
                wiki_info = (
                    f" | **Wiki pages:** {', '.join(rec['wiki_pages'])}"
                    if rec.get("wiki_pages")
                    else ""
                )
                lines.append(
                    f"#### Mode `{m}` (recall={_fmt_float(rec['para_recall'])}, "
                    f"precision={_fmt_float(rec['para_precision'])}, coverage={rec['coverage']}{wiki_info})"
                )
                lines.append("")
                lines.append(str(rec.get("answer") or ""))
                lines.append("")

    return "\n".join(lines) + "\n"


def write_csv(rows: list[dict[str, Any]], csv_path: Path) -> None:
    """Write one CSV row per question per mode."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "id",
        "mode",
        "answerable",
        "question",
        "expected_paras",
        "normalized_expected_paras",
        "cited_paras",
        "coverage",
        "reason",
        "para_recall",
        "para_precision",
        "unanswerable_pass",
        "invalid_citations_dropped",
        "prompt_tokens",
        "completion_tokens",
        "latency_ms",
        "wiki_pages",
        "live_calls",
        "cache_hits",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow(
                {
                    "id": r["id"],
                    "mode": r["mode"],
                    "answerable": r["answerable"],
                    "question": r["question"],
                    "expected_paras": ";".join(r["expected_paras"]),
                    "normalized_expected_paras": ";".join(
                        r.get("normalized_expected_paras") or r["expected_paras"]
                    ),
                    "cited_paras": ";".join(r["cited_paras"]),
                    "coverage": r["coverage"],
                    "reason": r["reason"],
                    "para_recall": "" if r["para_recall"] is None else f"{r['para_recall']:.4f}",
                    "para_precision": (
                        "" if r["para_precision"] is None else f"{r['para_precision']:.4f}"
                    ),
                    "unanswerable_pass": (
                        "" if r["unanswerable_pass"] is None else str(r["unanswerable_pass"])
                    ),
                    "invalid_citations_dropped": r["invalid_citations_dropped"],
                    "prompt_tokens": r["prompt_tokens"],
                    "completion_tokens": r["completion_tokens"],
                    "latency_ms": f"{r['latency_ms']:.2f}",
                    "wiki_pages": ";".join(r.get("wiki_pages") or []),
                    "live_calls": r["live_calls"],
                    "cache_hits": r["cache_hits"],
                }
            )


def run_comparison(
    questions: list[dict[str, Any]],
    modes: list[str],
    config: Config,
    report_path: Path = DEFAULT_REPORT_PATH,
    csv_path: Path = DEFAULT_CSV_PATH,
    delay: float = 0.0,
    budget: int | None = None,
    llm_cache_path: Path | None = None,
    chunks_path: Path = DEFAULT_CHUNKS_PATH,
    rescore: bool = False,
) -> dict[str, Any]:
    """Run the rules comparison across ``questions`` and ``modes`` and write report + CSV."""
    planned_calls = 0 if rescore else len(questions) * len(modes)
    print(
        f"Planned live LLM calls: ~{planned_calls} "
        f"({len(questions)} question(s) x {len(modes)} mode(s): {', '.join(modes)}"
        f"{', --rescore cache-only' if rescore else ''})"
    )

    valid_chunk_paras = load_chunk_para_paths(chunks_path)
    cache = DiskLLMCache(llm_cache_path) if llm_cache_path is not None else None
    tracker = RulesEvalTracker(
        budget=budget,
        cache=cache,
        delay_seconds=delay,
        cache_only=rescore,
    )
    rows: list[dict[str, Any]] = []
    partial = False

    try:
        with patch_rules_llm(tracker):
            for q in questions:
                qid = int(q["id"])
                q_text = str(q["question"])
                sub_qs = list(q.get("sub_questions") or []) or None
                expected_paras = [str(p) for p in (q.get("expected_paras") or [])]
                norm_expected_paras = normalize_expected_paras(expected_paras, valid_chunk_paras)
                answerable = bool(q.get("answerable", True))

                for mode in modes:
                    if tracker.budget_exhausted:
                        partial = True
                        break
                    tracker.reset_item()
                    mode_cfg = replace(config, rules_mode=mode, wiki_use_answers=False)
                    t0 = time.perf_counter()
                    try:
                        res = get_rules_answer(
                            q_text,
                            sub_questions=sub_qs,
                            config=mode_cfg,
                        )
                    except BudgetExhaustedError:
                        tracker.budget_exhausted = True
                        partial = True
                        break
                    except CacheMissInRescoreError:
                        tracker.skipped_uncached += 1
                        continue
                    latency_ms = (time.perf_counter() - t0) * 1000.0

                    if tracker.budget_exhausted:
                        partial = True
                        break
                    if tracker.rescore_missed:
                        tracker.skipped_uncached += 1
                        continue

                    cited_paras = [
                        str(c.get("para_path", "")).strip()
                        for c in (res.get("citations") or [])
                        if isinstance(c, dict) and str(c.get("para_path", "")).strip()
                    ]
                    recall, precision = score_para_recall_precision(
                        norm_expected_paras, cited_paras
                    )
                    unans_pass = score_unanswerable(
                        answerable=answerable,
                        coverage=str(res.get("coverage") or "none"),
                        answer_text=str(res.get("answer") or ""),
                    )
                    rows.append(
                        {
                            "id": qid,
                            "mode": mode,
                            "answerable": answerable,
                            "question": q_text,
                            "expected_paras": expected_paras,
                            "normalized_expected_paras": norm_expected_paras,
                            "cited_paras": cited_paras,
                            "coverage": str(res.get("coverage") or "none"),
                            "reason": str(res.get("reason") or ""),
                            "answer": str(res.get("answer") or ""),
                            "para_recall": recall,
                            "para_precision": precision,
                            "unanswerable_pass": unans_pass,
                            "invalid_citations_dropped": len(
                                res.get("unverified_citations") or []
                            ),
                            "prompt_tokens": tracker.item_prompt_tokens,
                            "completion_tokens": tracker.item_completion_tokens,
                            "latency_ms": latency_ms,
                            "wiki_pages": list(res.get("wiki_pages") or [])
                            if mode in ("wiki", "wiki_rag")
                            else [],
                            "live_calls": tracker.item_live_calls,
                            "cache_hits": tracker.item_cache_hits,
                        }
                    )
                if partial:
                    break
    finally:
        if cache is not None:
            cache.close()

    report_md = render_report(rows, questions, modes, tracker, partial=partial)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report_md, encoding="utf-8")
    write_csv(rows, csv_path)

    summaries = summarize_by_mode(rows, modes)
    print("\n" + render_summary_table(summaries))
    if partial:
        why = tracker.stop_reason or (
            f"Stopped cleanly before exceeding --budget {budget} live LLM calls"
        )
        print(f"\n{why} (wrote partial report to {report_path}).")

    return {
        "rows": rows,
        "summaries": summaries,
        "partial": partial,
        "live_calls": tracker.live_calls,
        "cache_hits": tracker.cache_hits,
        "skipped_uncached": tracker.skipped_uncached,
        "report_path": report_path,
        "csv_path": csv_path,
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for comparing rules modes on eval/rag_questions.json."""
    parser = argparse.ArgumentParser(
        description="Compare the rules modes on eval/rag_questions.json."
    )
    parser.add_argument(
        "--modes",
        default="rag,wiki",
        help=f"Comma-separated modes to compare ({', '.join(VALID_MODES)}). Default: rag,wiki",
    )
    parser.add_argument("--limit", type=int, default=None, help="Max number of questions to run.")
    parser.add_argument(
        "--ids",
        default=None,
        help="Comma-separated question IDs to run (e.g. 1,5,9).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.0,
        help="Delay in seconds between live LLM calls.",
    )
    parser.add_argument(
        "--budget",
        type=int,
        default=None,
        help="Stop before exceeding N live LLM calls and write a partial report.",
    )
    parser.add_argument(
        "--llm-cache",
        type=Path,
        default=None,
        help="Path to SQLite disk LLM cache (reuses DiskLLMCache from run_bank_eval.py).",
    )
    parser.add_argument(
        "--rescore",
        action="store_true",
        help="Re-score from --llm-cache only (zero live LLM calls; skip uncached items).",
    )
    parser.add_argument(
        "--chunks",
        type=Path,
        default=DEFAULT_CHUNKS_PATH,
        help=f"Path to chunks.jsonl for expected-para normalization (default: {DEFAULT_CHUNKS_PATH}).",
    )
    parser.add_argument(
        "--questions",
        type=Path,
        default=DEFAULT_QUESTIONS_PATH,
        help=f"Path to questions JSON (default: {DEFAULT_QUESTIONS_PATH}).",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=DEFAULT_REPORT_PATH,
        help=f"Path to output Markdown report (default: {DEFAULT_REPORT_PATH}).",
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=DEFAULT_CSV_PATH,
        help=f"Path to output CSV (default: {DEFAULT_CSV_PATH}).",
    )
    args = parser.parse_args(argv)

    modes = parse_modes(args.modes)
    id_list = (
        [int(tok.strip()) for tok in args.ids.split(",") if tok.strip()]
        if args.ids
        else None
    )
    questions = load_questions(args.questions, ids=id_list, limit=args.limit)
    cfg = load_config()
    run_comparison(
        questions=questions,
        modes=modes,
        config=cfg,
        report_path=args.report,
        csv_path=args.csv,
        delay=args.delay,
        budget=args.budget,
        llm_cache_path=args.llm_cache,
        chunks_path=args.chunks,
        rescore=args.rescore,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
