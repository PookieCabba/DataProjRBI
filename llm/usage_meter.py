"""Remembers what each AI service says is left, and what this app has used since it started."""

from collections.abc import Mapping
import threading
import time
from typing import Any

MINUTE_SECONDS = 60.0

# Name we use -> reply header. Groq counts requests per day and tokens per minute.
_HEADERS = {
    "calls_left": "x-ratelimit-remaining-requests",
    "calls_limit": "x-ratelimit-limit-requests",
    "tokens_left": "x-ratelimit-remaining-tokens",
    "tokens_limit": "x-ratelimit-limit-tokens",
}

_lock = threading.Lock()
_this_question = threading.local()  # The services used for the question on this thread.
_last_used: list[str] = []  # Holds one name: the service that answered the latest call.
_reported: dict[str, dict[str, int]] = {}
_reported_at: dict[str, float] = {}
_calls_made: dict[str, int] = {}
_tokens_used: dict[str, int] = {}


def reset() -> None:
    """Forget all numbers."""
    with _lock:
        for store in (_reported, _reported_at, _calls_made, _tokens_used):
            store.clear()
        _last_used.clear()


def note_headers(provider: str, headers: Mapping[str, Any] | None) -> None:
    """Save the limits that a service reports with its reply (Groq does)."""
    lowered = {str(k).lower(): str(v).strip() for k, v in (headers or {}).items()}
    found = {name: int(lowered[h]) for name, h in _HEADERS.items() if lowered.get(h, "").isdigit()}
    if found:
        with _lock:
            _reported.setdefault(provider, {}).update(found)
            _reported_at[provider] = time.monotonic()


def note_answer(provider: str, tokens: int) -> None:
    """Count one answered call and its tokens."""
    with _lock:
        _calls_made[provider] = _calls_made.get(provider, 0) + 1
        _tokens_used[provider] = _tokens_used.get(provider, 0) + tokens


def start_question() -> None:
    """Start a new list of the services that answer the current question."""
    _this_question.services = []


def note_used(provider: str) -> None:
    """Add a service to the list of the current question."""
    with _lock:
        _last_used[:] = [provider]
    services = getattr(_this_question, "services", None)
    if services is not None and provider not in services:
        services.append(provider)


def services_used() -> list[str]:
    """Return the services used for the current question, in order."""
    return list(getattr(_this_question, "services", None) or [])


def last_used() -> str:
    """Return the service that answered the latest call, or an empty string."""
    with _lock:
        return _last_used[0] if _last_used else ""


def summary(provider: str) -> dict[str, int | None]:
    """Return the numbers of one service. None means the service has not reported it."""
    with _lock:
        numbers: dict[str, int | None] = {name: None for name in _HEADERS}
        numbers.update(_reported.get(provider, {}))
        age = time.monotonic() - _reported_at.get(provider, 0.0)
        if numbers["tokens_limit"] is not None and age >= MINUTE_SECONDS:
            numbers["tokens_left"] = numbers["tokens_limit"]  # The limit per minute is full again.
        numbers["calls_made"] = _calls_made.get(provider, 0)
        numbers["tokens_used"] = _tokens_used.get(provider, 0)
        return numbers
