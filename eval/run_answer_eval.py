"""Run rag.answerer on eval/rag_questions.json and write eval/answer_report.md for manual review."""

import argparse
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import load_config
from rag.answerer import answer

QUESTIONS_PATH = Path("eval/rag_questions.json")
REPORT_PATH = Path("eval/answer_report.md")


def main() -> None:
    """Evaluate rag.answerer with optional --limit and --delay between LLM calls."""
    parser = argparse.ArgumentParser(description="Generate manual-review RAG answer report.")
    parser.add_argument("--limit", type=int, default=None, help="Maximum number of questions to run")
    parser.add_argument(
        "--ids",
        type=str,
        default=None,
        help="Comma-separated question IDs to run (e.g. 11,12,13,14,15)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=2.0,
        help="Seconds to sleep between LLM calls (default: 2.0)",
    )
    args = parser.parse_args()

    cfg = load_config()
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    if args.ids:
        target_ids = {int(x.strip()) for x in args.ids.split(",") if x.strip()}
        questions = [q for q in questions if int(q["id"]) in target_ids]
    if args.limit is not None:
        questions = questions[: args.limit]

    print(
        f"Will run {len(questions)} question(s) "
        f"(up to {len(questions)} LLM calls, delay={args.delay}s)."
    )

    lines = [
        "# RAG Answer Evaluation Report",
        "",
        f"- **Model**: `{cfg.llm_model}`",
        f"- **Questions run**: {len(questions)}",
        "",
    ]

    for idx, q in enumerate(questions):
        if idx > 0 and args.delay > 0:
            time.sleep(args.delay)

        res = answer(q["question"], config=cfg)
        cites_str = ", ".join(
            f"Para {c['para_path']} (p. {c['pages']})" for c in res["citations"]
        ) or "(none)"
        unverified_str = ", ".join(
            f"Para {p}" for p in res.get("unverified_citations", [])
        ) or "(none)"

        lines.extend(
            [
                f"## Q{q['id']}: {q['question']}",
                f"- **Expected answer**: {q['expected_answer']}",
                f"- **Expected paras**: `{q['expected_paras']}` (answerable={q['answerable']})",
                f"- **Model answer** (coverage={res['coverage']}, supported={res['supported']}, reason={res.get('reason', '')}): {res['answer']}",
                f"- **Citations**: {cites_str}",
                f"- **Unverified citations**: {unverified_str}",
                "",
            ]
        )
        print(f"Completed Q{q['id']} (supported={res['supported']})")

    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {REPORT_PATH}")


if __name__ == "__main__":
    main()

