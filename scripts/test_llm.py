"""Minimal smoke test for llm.client.generate."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from llm.client import generate


def main() -> None:
    """Send a simple prompt to the configured LLM and print the reply."""
    reply = generate(
        system_prompt="You are a concise assistant.",
        user_prompt="Reply with the word OK",
        temperature=0.0,
    )
    print(reply)


if __name__ == "__main__":
    main()

