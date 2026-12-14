"""Evaluate chat.router accuracy per route on eval/router_questions.json."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from chat.router import route_question
from config import load_config

QUESTIONS_PATH = Path("eval/router_questions.json")


def main() -> None:
    """Run router evaluation and print per-route accuracy and confusions."""
    parser = argparse.ArgumentParser(description="Evaluate chat.router on labeled questions.")
    parser.add_argument("--limit", type=int, default=None, help="Maximum questions to run")
    parser.add_argument("--delay", type=float, default=1.0, help="Delay between LLM calls (s)")
    parser.add_argument(
        "--routes",
        type=str,
        default=None,
        help="Comma-separated expected routes to include (e.g. both,smalltalk,out_of_scope)",
    )
    parser.add_argument(
        "--followups-only",
        action="store_true",
        help="Run only follow-up questions that have non-empty history",
    )
    args = parser.parse_args()

    cfg = load_config()
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    if args.routes:
        allowed_routes = {r.strip() for r in args.routes.split(",") if r.strip()}
        questions = [q for q in questions if q["expected_route"] in allowed_routes]
    if args.followups_only:
        questions = [q for q in questions if q.get("history")]
    if args.limit is not None:
        questions = questions[: args.limit]

    print(f"Will make {len(questions)} LLM call(s) (delay={args.delay}s).")

    per_route_total: dict[str, int] = defaultdict(int)
    per_route_correct: dict[str, int] = defaultdict(int)
    alt_passes: list[dict[str, object]] = []
    confusions: list[dict[str, object]] = []

    for idx, q in enumerate(questions):
        if idx > 0 and args.delay > 0:
            time.sleep(args.delay)

        res = route_question(q["message"], history=q.get("history", []), config=cfg)
        expected = q["expected_route"]
        acceptable = set(q.get("acceptable_routes", []))
        predicted = res["route"]

        per_route_total[expected] += 1
        if predicted == expected:
            per_route_correct[expected] += 1
        elif predicted in acceptable:
            per_route_correct[expected] += 1
            alt_passes.append(
                {
                    "id": q["id"],
                    "expected": expected,
                    "predicted": predicted,
                    "message": q["message"],
                }
            )
        else:
            confusions.append(
                {
                    "id": q["id"],
                    "expected": expected,
                    "predicted": predicted,
                    "message": q["message"],
                }
            )

    total_correct = sum(per_route_correct.values())
    total = len(questions)
    print(f"\nOverall accuracy: {total_correct}/{total} ({(total_correct / total * 100) if total else 0:.1f}%)")
    print("Per-route accuracy:")
    for route in sorted(per_route_total):
        c = per_route_correct[route]
        t = per_route_total[route]
        print(f"  - {route}: {c}/{t} ({(c / t * 100) if t else 0:.1f}%)")

    if alt_passes:
        print(f"\nAccepted via acceptable_routes ({len(alt_passes)}):")
        for item in alt_passes:
            print(
                f"  - Q{item['id']} (alt): {item['expected']} -> {item['predicted']} | {item['message']}"
            )

    print(f"\nConfusions ({len(confusions)}):")
    for conf in confusions:
        print(
            f"  - Q{conf['id']}: {conf['expected']} -> {conf['predicted']} | {conf['message']}"
        )


if __name__ == "__main__":
    main()

