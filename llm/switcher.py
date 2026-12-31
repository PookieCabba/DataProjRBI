"""Decides which AI service to use next, so that one service's limit never stops the app."""

from dataclasses import replace
import logging
import threading
import time

from config import Config

logger = logging.getLogger(__name__)

SHORT_REST_SECONDS = 60.0
SLOW_REST_SECONDS = 300.0
LONG_REST_SECONDS = 3600.0
SWITCH_TIMEOUT_SECONDS = 30.0

_lock = threading.Lock()
_switching_on = False
_rest_until: dict[str, float] = {}
_requests_left: dict[str, int] = {}
_on_reserve: set[str] = set()  # Resting to save the last requests, but still working.


def set_switching(on: bool) -> None:
    """Turn switching on or off and forget everything known about the services.

    Only the web app turns it on. Test runs keep one model, so their scores never mix two models.
    """
    global _switching_on
    with _lock:
        _switching_on = on
        _rest_until.clear()
        _requests_left.clear()
        _on_reserve.clear()


def note_requests_left(provider: str, requests_left: int) -> None:
    """Remember how many requests a service says are left today."""
    with _lock:
        _requests_left[provider] = requests_left


def services_to_try(cfg: Config) -> list[Config]:
    """Return one configuration per service, best choice first."""
    if not _switching_on or not cfg.llm_backup_provider:
        return [cfg]
    main = replace(cfg, llm_timeout_seconds=SWITCH_TIMEOUT_SECONDS)
    backup = replace(
        main,
        llm_provider=cfg.llm_backup_provider,
        llm_model=cfg.llm_backup_model,
        llm_reasoning_effort=cfg.llm_backup_reasoning_effort,
    )
    now = time.monotonic()
    with _lock:
        return sorted([main, backup], key=lambda c: _order(c.llm_provider, now))


def _order(provider: str, now: float) -> tuple[int, float]:
    """Sort key: ready services first, then one on its reserve, then one that failed.

    Equal keys keep the main service first.
    """
    seconds_left = max(0.0, _rest_until.get(provider, 0.0) - now)
    if seconds_left == 0:
        return (0, 0.0)
    return (1 if provider in _on_reserve else 2, seconds_left)


def rest(provider: str, seconds: float, why: str, on_reserve: bool = False) -> None:
    """Stop choosing a service first for some time."""
    with _lock:
        _rest_until[provider] = time.monotonic() + seconds
        if on_reserve:
            _on_reserve.add(provider)
        else:
            _on_reserve.discard(provider)
    logger.warning("AI service switch: %s rests for %.0f s (%s).", provider, seconds, why)


def rest_if_nearly_used_up(cfg: Config) -> None:
    """After a good reply, rest the service if only the reserve of today's requests is left."""
    with _lock:
        left = _requests_left.get(cfg.llm_provider)
    if left is not None and left <= cfg.llm_switch_reserve:
        rest(cfg.llm_provider, LONG_REST_SECONDS, f"{left} requests left today", on_reserve=True)
