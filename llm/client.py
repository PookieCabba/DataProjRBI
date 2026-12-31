"""Swappable LLM client with retry, error handling, usage tracking, and JSONL call logging."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import partial
import json
import logging
import os
from pathlib import Path
import re
import threading
import time
from typing import Any

from google import genai
from google.genai import errors, types
import httpx

from config import Config, load_config
from llm import switcher, usage_meter

logger = logging.getLogger(__name__)

DEFAULT_LOG_PATH = Path("logs/llm_calls.jsonl")
MAX_ATTEMPTS = 3
MAX_429_RETRIES = 3
MAX_429_WAIT_SECONDS = 60.0
DAILY_LIMIT_WAIT_SECONDS = 3600.0
BACKOFF_SECONDS = 1.0

_drop_optional_gemini_settings = False
_drop_reasoning_effort = False
_usage_local = threading.local()
_observed_tpm_limit: int | None = None

_TRY_AGAIN_RE = re.compile(
    r"(?:try\s+again|retry)\s+in\s+(?:(\d+)\s*m)?\s*(\d+(?:\.\d+)?)\s*(ms|s)\b",
    re.IGNORECASE,
)

ProviderFn = Callable[[Config, str, str, float, int | None], str]


@dataclass(frozen=True)
class _ChatService:
    """Where one OpenAI-style AI service is, and how long to wait for it."""

    name: str
    url: str
    key_name: str
    timeout_seconds: float
    default_wait_seconds: float | None = None  # Used when a 429 reply gives no waiting time.


_GROQ = _ChatService(
    name="Groq",
    url="https://api.groq.com/openai/v1/chat/completions",
    key_name="GROQ_API_KEY",
    timeout_seconds=30.0,
)
_NVIDIA = _ChatService(
    name="NVIDIA",
    url="https://integrate.api.nvidia.com/v1/chat/completions",
    key_name="NVIDIA_API_KEY",
    timeout_seconds=120.0,
    default_wait_seconds=15.0,
)

_GEMINI = _ChatService(
    name="Gemini",
    url="https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
    key_name="GEMINI_API_KEY",
    timeout_seconds=60.0,
    default_wait_seconds=15.0,
)


class LLMConfigError(RuntimeError):
    """Non-retryable LLM configuration error (missing/invalid key or 404 model not found)."""

    def __init__(self, message: str, code: int | None = None) -> None:
        super().__init__(message)
        self.code = code


class LLMRateLimitError(RuntimeError):
    """HTTP 429 rate-limit error carrying optional provider-supplied wait duration."""

    def __init__(
        self,
        message: str,
        retry_after: float | None = None,
        exhausted_retries: bool = False,
        daily_limit_reached: bool = False,
    ) -> None:
        super().__init__(message)
        self.code = 429
        self.retry_after = retry_after
        self.exhausted_retries = exhausted_retries
        self.daily_limit_reached = daily_limit_reached


class LLMEmptyResponseError(RuntimeError):
    """Provider returned HTTP 200 but no visible answer text."""

    def __init__(self, finish_reason: str | None, completion_tokens: int | None) -> None:
        super().__init__(
            f"LLM returned an empty response (finish_reason={finish_reason!r}, "
            f"completion_tokens={completion_tokens})"
        )
        self.code = None
        self.finish_reason = finish_reason
        self.completion_tokens = completion_tokens


def record_usage(prompt_tokens: int, completion_tokens: int, total_tokens: int | None = None) -> None:
    """Record token usage for the most recent LLM call on the current thread."""
    total = total_tokens if total_tokens is not None else (prompt_tokens + completion_tokens)
    _usage_local.last_usage = {
        "prompt_tokens": int(prompt_tokens),
        "completion_tokens": int(completion_tokens),
        "total_tokens": int(total),
    }


def get_last_usage() -> dict[str, int] | None:
    """Return token usage dict from the most recent LLM call on this thread, if any."""
    usage = getattr(_usage_local, "last_usage", None)
    return dict(usage) if isinstance(usage, dict) else None


def clear_last_usage() -> None:
    """Reset the recorded token usage and daily-limit flag on the current thread."""
    _usage_local.last_usage = None
    _usage_local.daily_limit_reached = False


def was_daily_limit_reached() -> bool:
    """Return True if the current thread hit a 429 requesting >60s wait."""
    return bool(getattr(_usage_local, "daily_limit_reached", False))


def get_observed_tpm_limit() -> int | None:
    """Return the most recently observed provider TPM limit header, if any."""
    return _observed_tpm_limit


def parse_retry_wait_seconds(body_text: str, headers: Mapping[str, Any] | None = None) -> float | None:
    """Extract wait duration in seconds from Groq 'try again in Xs' body or Retry-After header."""
    if body_text:
        match = _TRY_AGAIN_RE.search(body_text)
        if match:
            minutes = int(match.group(1)) if match.group(1) else 0
            val = float(match.group(2))
            unit = match.group(3).lower()
            seconds = minutes * 60.0 + (val / 1000.0 if unit == "ms" else val)
            if seconds > 0:
                return seconds

    if headers:
        raw_header = None
        for k, v in headers.items():
            if str(k).lower() == "retry-after":
                raw_header = str(v).strip()
                break
        if raw_header:
            cleaned = raw_header.rstrip("sS").strip()
            try:
                val = float(cleaned)
                if val > 0:
                    return val
            except ValueError:
                pass
    return None


def _is_auth_or_not_found_gemini_error(exc: errors.APIError) -> bool:
    """Return True if the Gemini APIError indicates missing/invalid key or 404 model not found."""
    code = getattr(exc, "code", None)
    msg = str(exc).lower()
    return (
        code in (401, 403, 404)
        or "api key not valid" in msg
        or "api_key_invalid" in msg
        or "not found" in msg
    )


def _is_retryable_error(exc: Exception) -> bool:
    """Return True for transient rate-limit or server/network errors."""
    if isinstance(exc, LLMConfigError):
        return False
    if isinstance(exc, errors.APIError):
        code = getattr(exc, "code", None)
        return code == 429 or (isinstance(code, int) and code >= 500)
    if isinstance(exc, httpx.TransportError):
        return True
    return isinstance(exc, (TimeoutError, ConnectionError, OSError))


def _is_invalid_argument_400(exc: errors.APIError) -> bool:
    """Return True if the Gemini APIError is a 400 INVALID_ARGUMENT."""
    code = getattr(exc, "code", None)
    status = str(getattr(exc, "status", "")).upper()
    msg = str(exc).upper()
    return code == 400 and (status == "INVALID_ARGUMENT" or "INVALID_ARGUMENT" in msg)


def _call_gemini(
    config: Config,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
    max_output_tokens: int | None = None,
) -> str:
    """Call the Google Gemini API using the ``google-genai`` SDK."""
    global _drop_optional_gemini_settings
    if not config.gemini_api_key:
        raise LLMConfigError("Missing GEMINI_API_KEY. Set it in .env before calling Gemini.")

    client = genai.Client(api_key=config.gemini_api_key)
    base_kwargs: dict[str, object] = {
        "system_instruction": system_prompt,
        "temperature": temperature,
    }
    gen_kwargs = dict(base_kwargs)
    sent_optional: list[str] = []

    if not _drop_optional_gemini_settings:
        if max_output_tokens is not None:
            gen_kwargs["max_output_tokens"] = max_output_tokens
            sent_optional.append("max_output_tokens")
        if config.llm_thinking_budget is not None and hasattr(types, "ThinkingConfig"):
            gen_kwargs["thinking_config"] = types.ThinkingConfig(
                thinking_budget=config.llm_thinking_budget
            )
            sent_optional.append("thinking_config")

    try:
        response = client.models.generate_content(
            model=config.llm_model,
            contents=user_prompt,
            config=types.GenerateContentConfig(**gen_kwargs),
        )
    except errors.APIError as exc:
        if sent_optional and _is_invalid_argument_400(exc):
            _drop_optional_gemini_settings = True
            print(
                f"Warning: Gemini returned 400 INVALID_ARGUMENT; dropping {', '.join(sent_optional)} for this session."
            )
            response = client.models.generate_content(
                model=config.llm_model,
                contents=user_prompt,
                config=types.GenerateContentConfig(**base_kwargs),
            )
        else:
            raise

    usage_meta = getattr(response, "usage_metadata", None)
    if usage_meta is not None:
        p_tok = int(getattr(usage_meta, "prompt_token_count", 0) or 0)
        c_tok = int(getattr(usage_meta, "candidates_token_count", 0) or 0)
        t_tok = int(getattr(usage_meta, "total_token_count", 0) or (p_tok + c_tok))
        record_usage(p_tok, c_tok, t_tok)

    return (response.text or "").strip()


def _record_groq_headers(headers: Mapping[str, Any] | None) -> None:
    global _observed_tpm_limit
    if not headers:
        return
    for k, v in headers.items():
        if str(k).lower() == "x-ratelimit-limit-tokens":
            try:
                val = int(str(v).strip())
                if val > 0:
                    _observed_tpm_limit = val
            except ValueError:
                pass
            break


def _record_requests_left(provider: str, headers: Mapping[str, Any] | None) -> None:
    """Pass on the number of requests left today, if the service reports it (Groq does)."""
    for k, v in (headers or {}).items():
        if str(k).lower() == "x-ratelimit-remaining-requests":
            try:
                switcher.note_requests_left(provider, int(str(v).strip()))
            except ValueError:
                pass
            break


def _json_at_end(text: str) -> str:
    """Return the JSON object that a text ends with, or an empty string."""
    text = text.strip()
    decoder = json.JSONDecoder()
    start = text.find("{")
    while start >= 0:
        try:
            _, end = decoder.raw_decode(text, start)
        except json.JSONDecodeError:
            end = -1
        if end == len(text):
            return text[start:]
        start = text.find("{", start + 1)
    return ""


def _close_json(text: str) -> str:
    """Add the closing brackets that a finished JSON reply left out, or return the text unchanged.

    A bracket can be missing at the end, or in the middle: ``{"parts": [{...}, "answer": "..."}``.
    """
    if not text.startswith("{"):
        return text
    fixed: list[str] = []
    closers: list[str] = []
    commas: list[int] = []  # For each open bracket, where its last comma is in ``fixed``.
    in_string = escaped = False
    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char in "{[":
            closers.append("}" if char == "{" else "]")
            commas.append(-1)
        elif char in "}]":
            if not closers or closers.pop() != char:
                return text
            commas.pop()
        elif char == "," and commas:
            commas[-1] = len(fixed)
        elif char == ":" and closers and closers[-1] == "]":
            # A list has no "key": value pairs, so the list ended before this key.
            if commas[-1] < 0:
                return text
            fixed.insert(commas[-1], "]")
            closers.pop()
            commas.pop()
            if commas:
                commas[-1] = -1
        fixed.append(char)
    if in_string:
        return text
    closed = "".join(fixed) + "".join(reversed(closers))
    try:
        json.loads(closed)
    except json.JSONDecodeError:
        return text
    return closed


def _call_chat_api(
    service: _ChatService,
    config: Config,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
    max_output_tokens: int | None = None,
) -> str:
    """Call an OpenAI-style chat completions API (Groq, NVIDIA or Gemini) via ``httpx``."""
    global _drop_reasoning_effort
    api_key = os.getenv(service.key_name, "").strip()
    if not api_key:
        raise LLMConfigError(
            f"Missing {service.key_name}. Set it in .env before calling {service.name}."
        )

    payload: dict[str, object] = {
        "model": config.llm_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
    }
    is_groq = service is _GROQ
    if not is_groq:
        payload["stream"] = False  # NVIDIA sends the reply in small pieces by default.
    if max_output_tokens is not None:
        payload["max_tokens"] = max_output_tokens
    if config.llm_reasoning_effort and not (is_groq and _drop_reasoning_effort):
        payload["reasoning_effort"] = config.llm_reasoning_effort

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    timeout_seconds = config.llm_timeout_seconds or service.timeout_seconds
    resp = httpx.post(
        service.url,
        headers=headers,
        json=payload,
        timeout=timeout_seconds,
    )
    _record_groq_headers(getattr(resp, "headers", None))

    if is_groq and resp.status_code == 400 and "reasoning_effort" in payload:
        _drop_reasoning_effort = True
        logger.warning(
            "Groq returned HTTP 400 with reasoning_effort=%r; dropping reasoning_effort and retrying.",
            payload.get("reasoning_effort"),
        )
        payload.pop("reasoning_effort", None)
        resp = httpx.post(
            service.url,
            headers=headers,
            json=payload,
            timeout=timeout_seconds,
        )
        _record_groq_headers(getattr(resp, "headers", None))

    _record_requests_left(config.llm_provider, getattr(resp, "headers", None))
    usage_meter.note_headers(config.llm_provider, getattr(resp, "headers", None))

    bad_gemini_key = resp.status_code == 400 and "api key" in resp.text.lower()
    if resp.status_code in (401, 403) or bad_gemini_key:
        raise LLMConfigError(
            f"Invalid or unauthorized API key for {service.name} (HTTP {resp.status_code}): {resp.text[:200]}",
            code=resp.status_code,
        )
    if resp.status_code == 404:
        raise LLMConfigError(
            f"Model {config.llm_model!r} not found on {service.name} (HTTP 404): {resp.text[:200]}",
            code=404,
        )
    if resp.status_code == 429:
        wait_s = parse_retry_wait_seconds(resp.text, getattr(resp, "headers", None))
        if "PerDay" in resp.text:  # Gemini's daily limit, whatever waiting time it gives.
            wait_s = DAILY_LIMIT_WAIT_SECONDS
        raise LLMRateLimitError(
            f"{service.name} rate limit HTTP 429: {resp.text[:200]}",
            retry_after=wait_s if wait_s is not None else service.default_wait_seconds,
        )
    if resp.status_code == 202 or resp.status_code >= 500:  # 202: accepted, but no answer yet.
        raise ConnectionError(
            f"{service.name} transient error HTTP {resp.status_code}: {resp.text[:200]}"
        )
    resp.raise_for_status()

    data = resp.json()
    usage = data.get("usage")
    if isinstance(usage, dict):
        p_tok = int(usage.get("prompt_tokens") or 0)
        c_tok = int(usage.get("completion_tokens") or 0)
        t_tok = int(usage.get("total_tokens") or (p_tok + c_tok))
        record_usage(p_tok, c_tok, t_tok)
        usage_meter.note_answer(config.llm_provider, t_tok)

    choices = data.get("choices") or []
    first = choices[0] if choices else {}
    message = first.get("message") or {}
    content = str(message.get("content") or "").strip()
    finish_reason = first.get("finish_reason")
    if not content and finish_reason == "stop":
        # Some models write their finished JSON answer at the end of the reasoning field.
        reasoning = message.get("reasoning") or message.get("reasoning_content") or ""
        content = _json_at_end(str(reasoning))
        if content:
            logger.info("%s put the JSON answer in the reasoning field; using it.", service.name)
    if not content:
        c_tok = int(usage.get("completion_tokens") or 0) if isinstance(usage, dict) else None
        raise LLMEmptyResponseError(finish_reason, c_tok)
    if finish_reason == "stop":  # A reply cut off by the token limit is really incomplete, so leave it.
        content = _close_json(content)
    return content


_PROVIDERS: dict[str, ProviderFn] = {
    "gemini": _call_gemini,
    "groq": partial(_call_chat_api, _GROQ),
    "nvidia": partial(_call_chat_api, _NVIDIA),
    "gemini-flash": partial(_call_chat_api, _GEMINI),
    "gemini-lite": partial(_call_chat_api, _GEMINI),
}


def _log_call(
    log_path: Path,
    provider: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    response: str,
    usage: dict[str, int] | None = None,
) -> None:
    """Append a single LLM call record to ``logs/llm_calls.jsonl``."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    record: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "provider": provider,
        "model": model,
        "system_prompt": system_prompt,
        "user_prompt": user_prompt,
        "response": response,
    }
    if usage is not None:
        record["usage"] = usage
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def generate(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.0,
    config: Config | None = None,
    log_path: Path = DEFAULT_LOG_PATH,
    max_output_tokens: int | None = None,
) -> str:
    """Generate text, and use the backup AI service when the main one cannot answer.

    Without switching (see ``llm/switcher.py``) only the configured service is used.
    """
    cfg = config or load_config()
    tokens_needed = (len(system_prompt) + len(user_prompt)) // 4  # About 4 characters per token.
    choices = switcher.services_to_try(cfg, tokens_needed)
    for choice in choices[:-1]:
        try:
            reply = _generate_with(
                choice, system_prompt, user_prompt, temperature, log_path, max_output_tokens, quick=True
            )
        except (
            LLMRateLimitError,
            LLMConfigError,
            LLMEmptyResponseError,
            httpx.HTTPError,
            errors.APIError,
            OSError,
        ) as exc:
            switcher.rest(choice.llm_provider, _rest_seconds(exc), type(exc).__name__)
            continue
        switcher.rest_if_nearly_used_up(choice)
        usage_meter.note_used(choice.llm_provider)
        return reply

    reply = _generate_with(
        choices[-1], system_prompt, user_prompt, temperature, log_path, max_output_tokens
    )
    if len(choices) > 1:
        switcher.rest_if_nearly_used_up(choices[-1])
    usage_meter.note_used(choices[-1].llm_provider)
    return reply


def _rest_seconds(exc: Exception) -> float:
    """Return how long a service should rest after this error."""
    if isinstance(exc, LLMConfigError):
        return switcher.LONG_REST_SECONDS
    if isinstance(exc, LLMRateLimitError) and (exc.retry_after or 0) > MAX_429_WAIT_SECONDS:
        return switcher.LONG_REST_SECONDS
    if isinstance(exc, httpx.TimeoutException):
        return switcher.SLOW_REST_SECONDS
    return switcher.SHORT_REST_SECONDS


def _generate_with(
    cfg: Config,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
    log_path: Path,
    max_output_tokens: int | None,
    quick: bool = False,
) -> str:
    """Ask one AI service, with retries and JSONL logging. ``quick`` gives up at the first error."""
    provider_fn = _PROVIDERS.get(cfg.llm_provider)
    if provider_fn is None:
        supported = ", ".join(sorted(_PROVIDERS))
        raise LLMConfigError(
            f"Unsupported LLM_PROVIDER: {cfg.llm_provider!r}. Supported: {supported}."
        )

    clear_last_usage()
    max_total_attempts = MAX_429_RETRIES + 1
    last_exc: Exception | None = None

    empty_retries_done = 0
    for attempt_idx in range(max_total_attempts):
        try:
            reply = provider_fn(
                cfg, system_prompt, user_prompt, temperature, max_output_tokens
            )
            _log_call(
                log_path=log_path,
                provider=cfg.llm_provider,
                model=cfg.llm_model,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response=reply,
                usage=get_last_usage(),
            )
            return reply
        except LLMRateLimitError as exc:
            last_exc = exc
            if quick:
                raise
            if exc.retry_after is not None and exc.retry_after > MAX_429_WAIT_SECONDS:
                exc.daily_limit_reached = True
                exc.exhausted_retries = True
                _usage_local.daily_limit_reached = True
                logger.error(
                    "Rate limited (429) with %.2fs wait (> %.0fs); daily limit reached.",
                    exc.retry_after,
                    MAX_429_WAIT_SECONDS,
                )
                raise
            if attempt_idx >= MAX_429_RETRIES:
                exc.exhausted_retries = True
                raise
            wait_s = (
                exc.retry_after
                if exc.retry_after is not None
                else BACKOFF_SECONDS * (2**attempt_idx)
            )
            logger.warning(
                "Rate limited (429); sleeping %.2fs before retry %d/%d.",
                wait_s,
                attempt_idx + 1,
                MAX_429_RETRIES,
            )
            time.sleep(wait_s)
        except LLMEmptyResponseError as exc:
            last_exc = exc
            logger.warning(
                "Empty LLM reply (finish_reason=%r, completion_tokens=%s) on attempt %d.",
                exc.finish_reason,
                exc.completion_tokens,
                attempt_idx + 1,
            )
            _log_call(
                log_path=log_path,
                provider=cfg.llm_provider,
                model=cfg.llm_model,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response="",
                usage=get_last_usage(),
            )
            if quick or empty_retries_done >= 1:
                raise
            empty_retries_done += 1
            max_output_tokens = max_output_tokens * 2 if max_output_tokens else 4000
        except errors.APIError as exc:
            if _is_auth_or_not_found_gemini_error(exc):
                code = getattr(exc, "code", None)
                raise LLMConfigError(
                    f"Gemini configuration error (HTTP {code}): {exc}",
                    code=code if isinstance(code, int) else None,
                ) from exc
            last_exc = exc
            is_429 = getattr(exc, "code", None) == 429
            limit = MAX_429_RETRIES if is_429 else (MAX_ATTEMPTS - 1)
            if quick or not _is_retryable_error(exc) or attempt_idx >= limit:
                raise
            time.sleep(BACKOFF_SECONDS * (2**attempt_idx))
        except LLMConfigError:
            raise
        except Exception as exc:
            last_exc = exc
            too_slow = cfg.llm_timeout_seconds is not None and isinstance(exc, httpx.TimeoutException)
            if quick or too_slow or not _is_retryable_error(exc) or attempt_idx >= (MAX_ATTEMPTS - 1):
                raise
            time.sleep(BACKOFF_SECONDS * (2**attempt_idx))

    raise RuntimeError(f"LLM call failed after retries: {last_exc}")
