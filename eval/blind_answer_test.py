"""Fair test of whole answers: RAG, wiki and NotebookLM on 20 new rules questions, marked blind.

Usage:
    python eval/blind_answer_test.py run     # Ask all three systems (real AI calls).
    python eval/blind_answer_test.py mark    # Mark the answers without seeing which system wrote them.
    python eval/blind_answer_test.py score   # Show the result, once every answer is marked.
"""

from __future__ import annotations

import argparse
from dataclasses import replace
import json
from pathlib import Path
import random
import re
import sys
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import load_config
from eval.run_rules_compare import load_questions, run_comparison

QUESTIONS_PATH = ROOT / "eval" / "answer_test_questions.json"
RESULT_DIR = ROOT / "eval" / "answer_test"
CACHE_PATH = ROOT / "eval" / "rules_llm_cache.sqlite"
MODES: tuple[str, ...] = ("rag", "wiki", "notebook")
MARKS: dict[str, str] = {"r": "right", "p": "partly right", "w": "wrong"}
CLEAR_LEAD = 3  # Decided before the run: a smaller lead on 20 questions is a tie.

_TAG_RE = re.compile(r"\s*\[Para[^\]]*\]", re.IGNORECASE)


def blind_order(question_id: int) -> list[str]:
    """Return the systems in a mixed order that is always the same for one question."""
    order = list(MODES)
    random.Random(f"fair-order-{question_id}").shuffle(order)
    return order


def plain_answer(text: str) -> str:
    """Drop the paragraph tags and bold marks, so the layout gives away less about the system."""
    return _TAG_RE.sub("", text).replace("**", "").strip()


def run_test(budget: int, delay: float) -> int:
    """Ask every question once per system and save the answers. Saved replies are reused."""
    cfg = replace(load_config(), notebook_focused=False)  # NotebookLM's normal wording.
    questions = load_questions(QUESTIONS_PATH)
    RESULT_DIR.mkdir(parents=True, exist_ok=True)
    result = run_comparison(
        questions=questions,
        modes=list(MODES),
        config=cfg,
        report_path=RESULT_DIR / "paragraph_scores.md",
        csv_path=RESULT_DIR / "paragraph_scores.csv",
        delay=delay,
        budget=budget,
        llm_cache_path=CACHE_PATH,
    )
    answers: dict[str, dict[str, str]] = {}
    for row in result["rows"]:
        if row["coverage"] != "error":
            answers.setdefault(str(row["id"]), {})[row["mode"]] = row["answer"]
    done = sum(len(by_mode) for by_mode in answers.values())
    wanted = len(questions) * len(MODES)
    if done < wanted:
        print(f"\nOnly {done} of {wanted} answers are ready. Run the same command again later.")
        return 1
    saved = {"model": f"{cfg.llm_provider} / {cfg.llm_model}", "answers": answers}
    path = RESULT_DIR / "answers.json"
    path.write_text(json.dumps(saved, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nAll {wanted} answers are saved. Next: mark them.")
    return 0


def _load(marks_path: Path) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, dict[str, str]]]:
    """Load the questions, the saved answers and the marks given so far."""
    answers_path = RESULT_DIR / "answers.json"
    if not answers_path.exists():
        raise SystemExit("There are no saved answers yet. Use 'run' first.")
    saved = json.loads(answers_path.read_text(encoding="utf-8"))
    marks = json.loads(marks_path.read_text(encoding="utf-8")) if marks_path.exists() else {}
    return load_questions(QUESTIONS_PATH), saved, marks


def mark_answers(marks_path: Path, ask: Callable[[str], str] = input) -> int:
    """Show one answer at a time and save each mark at once, so marking can stop and go on later."""
    questions, saved, marks = _load(marks_path)
    total = len(questions) * len(MODES)
    print("r = right: every needed fact is there and nothing in the answer is wrong")
    print("p = partly right: a needed fact is missing, but nothing is wrong")
    print("w = wrong: something is wrong, or there is no real answer")
    print("q = stop and go on later")
    for q in questions:
        qid = str(q["id"])
        given = marks.setdefault(qid, {})
        for number, mode in enumerate(blind_order(int(q["id"])), 1):
            if str(number) in given:
                continue
            count = sum(len(m) for m in marks.values())
            print(f"\n{'=' * 70}\n{count + 1} of {total}   Question {qid}: {q['question']}")
            print("\nA right answer needs:")
            for fact in q["required_facts"]:
                print(f"  * {fact}")
            print(f"\nANSWER {number}:\n{plain_answer(saved['answers'][qid][mode])}\n")
            reply = ""
            while reply not in (*MARKS, "q"):
                reply = ask("Mark r, p, w or q: ").strip().lower()
            if reply == "q":
                print("Saved. Use the same command to go on.")
                return 0
            given[str(number)] = reply
            marks_path.write_text(json.dumps(marks, indent=2) + "\n", encoding="utf-8")
    print("\nEvery answer is marked. Next: score.")
    return 0


def score_marks(marks_path: Path) -> int:
    """Match the marks to the systems, print the result and save it as a report."""
    questions, saved, marks = _load(marks_path)
    counts = {mode: dict.fromkeys(MARKS, 0) for mode in MODES}
    rows: list[str] = []
    for q in questions:
        given = marks.get(str(q["id"]), {})
        if len(given) < len(MODES):
            print("Some answers are not marked yet. Use 'mark' first.")
            return 1
        by_mode = {m: given[str(n)] for n, m in enumerate(blind_order(int(q["id"])), 1)}
        for mode, mark in by_mode.items():
            counts[mode][mark] += 1
        cells = " | ".join(MARKS[by_mode[mode]] for mode in MODES)
        rows.append(f"| {q['id']} | {q['question']} | {cells} |")

    ranked = sorted(MODES, key=lambda m: counts[m]["r"], reverse=True)
    lead = counts[ranked[0]]["r"] - counts[ranked[1]]["r"]
    if lead >= CLEAR_LEAD:
        verdict = f"{ranked[0]} is clearly ahead, by {lead} right answers."
    else:
        verdict = f"No clear winner: the lead is {lead}, and it must be at least {CLEAR_LEAD}."

    lines = [
        "# Blind answer test",
        "",
        f"- {len(questions)} new rules questions, one run per system, marked without seeing the system.",
        f"- Model for rag and wiki: {saved['model']}",
        f"- Result: {verdict}",
        "",
        "| System | Right | Partly right | Wrong |",
        "| --- | ---: | ---: | ---: |",
        *(f"| {m} | {counts[m]['r']} | {counts[m]['p']} | {counts[m]['w']} |" for m in MODES),
        "",
        "| ID | Question | " + " | ".join(MODES) + " |",
        "| --- | --- | " + " | ".join("---" for _ in MODES) + " |",
        *rows,
    ]
    report = "\n".join(lines) + "\n"
    marks_path.with_suffix(".md").write_text(report, encoding="utf-8")
    print(report)
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run one of the three steps."""
    parser = argparse.ArgumentParser(description="Blind answer test: run, mark, score.")
    parser.add_argument("step", choices=("run", "mark", "score"))
    parser.add_argument("--budget", type=int, default=70, help="Most live calls in one run.")
    parser.add_argument("--delay", type=float, default=5.0, help="Seconds between live calls.")
    parser.add_argument("--marks", default="marks", help="Name of the marks file, one per person.")
    args = parser.parse_args(argv)
    if args.step == "run":
        return run_test(args.budget, args.delay)
    marks_path = RESULT_DIR / f"{args.marks}.json"
    return mark_answers(marks_path) if args.step == "mark" else score_marks(marks_path)


if __name__ == "__main__":
    raise SystemExit(main())
