"""Find how many calls per minute NVIDIA allows for Nemotron: tiny calls, a little faster each minute."""

from concurrent.futures import ThreadPoolExecutor
import os
import time

from dotenv import load_dotenv
import httpx

URL = "https://integrate.api.nvidia.com/v1/chat/completions"
MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"
CALLS_PER_MINUTE = (20, 30, 40, 50, 60)  # Stops at 60, because this is a free shared service.
PAUSE_SECONDS = 60.0  # So that one round does not count towards the next one.


def ask_once(key: str) -> tuple[int, dict[str, str]]:
    """Send one tiny question. Return the HTTP status and the reply headers about limits."""
    try:
        reply = httpx.post(
            URL,
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": MODEL,
                "messages": [{"role": "user", "content": "Reply with OK."}],
                "max_tokens": 5,
                "reasoning_effort": "none",
                "stream": False,
            },
            timeout=60.0,
        )
    except httpx.HTTPError as exc:
        print(f"  no reply: {type(exc).__name__}")
        return 0, {}
    found = {k: v for k, v in reply.headers.items() if "limit" in k.lower() or "retry" in k.lower()}
    return reply.status_code, found


def run_round(calls: int, key: str) -> list[tuple[int, dict[str, str]]]:
    """Spread ``calls`` calls over one minute, and stop sending after the first HTTP 429."""
    replies = []
    with ThreadPoolExecutor(max_workers=20) as pool:
        for _ in range(calls):
            if any(r.done() and r.result()[0] == 429 for r in replies):
                break
            replies.append(pool.submit(ask_once, key))
            time.sleep(60.0 / calls)
    return [r.result() for r in replies]


def main() -> None:
    """Raise the speed round by round until NVIDIA refuses a call."""
    load_dotenv()
    key = os.getenv("NVIDIA_API_KEY", "").strip()
    if not key:
        raise SystemExit("NVIDIA_API_KEY is missing in .env.")
    for number, calls in enumerate(CALLS_PER_MINUTE):
        if number:
            time.sleep(PAUSE_SECONDS)
        replies = run_round(calls, key)
        statuses = [status for status, _ in replies]
        good, refused = statuses.count(200), statuses.count(429)
        other = len(statuses) - good - refused
        print(f"{calls} per minute: {good} answered, {refused} refused (429), {other} other")
        if refused:
            print(f"Limit reached. Headers: {next(h for s, h in replies if s == 429) or 'none'}")
            return
        if other > good:
            print("Too many other errors, so the test stops without a result.")
            return
    print(f"No limit reached up to {CALLS_PER_MINUTE[-1]} calls per minute.")


if __name__ == "__main__":
    main()
