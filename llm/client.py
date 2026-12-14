"""Swappable LLM client with retry, error handling, and JSONL call logging."""

from collections.abc import Callable
from datetime import datetime, timezone
import json
from pathlib import Path
import time

from google import genai
from google.genai import errors, types

from config import Config, load_config

DEFAULT_LOG_PATH = Path("logs/llm_calls.jsonl")
MAX_ATTEMPTS = 3
BACKOFF_SECONDS = 1.0

_drop_optional_gemini_settings = False

ProviderFn = Callable[[Config, str, str, float, int | None], str]


def _is_auth_error(exc: errors.APIError) -> bool:
    """Return True if the Gemini APIError indicates a missing or invalid API key."""
    code = getattr(exc, "code", None)
    msg = str(exc).lower()
    return code in (401, 403) or "api key not valid" in msg or "api_key_invalid" in msg


def _is_retryable_error(exc: Exception) -> bool:
    """Return True for transient rate-limit or server/network errors."""
    if isinstance(exc, errors.APIError):
        code = getattr(exc, "code", None)
        return code == 429 or (isinstance(code, int) and code >= 500)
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
        raise ValueError("Missing GEMINI_API_KEY. Set it in .env before calling Gemini.")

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

    return (response.text or "").strip()


_PROVIDERS: dict[str, ProviderFn] = {
    "gemini": _call_gemini,
}


def _log_call(
    log_path: Path,
    provider: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    response: str,
) -> None:
    """Append a single LLM call record to ``logs/llm_calls.jsonl``."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "provider": provider,
        "model": model,
        "system_prompt": system_prompt,
        "user_prompt": user_prompt,
        "response": response,
    }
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
    """Generate text from the configured LLM provider with retries and JSONL logging."""
    cfg = config or load_config()
    provider_fn = _PROVIDERS.get(cfg.llm_provider)
    if provider_fn is None:
        supported = ", ".join(sorted(_PROVIDERS))
        raise ValueError(
            f"Unsupported LLM_PROVIDER: {cfg.llm_provider!r}. Supported: {supported}."
        )

    last_exc: Exception | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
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
            )
            return reply
        except errors.APIError as exc:
            if _is_auth_error(exc):
                raise RuntimeError(
                    "Invalid or unauthorized API key for Gemini. Check GEMINI_API_KEY in .env."
                ) from exc
            last_exc = exc
            if not _is_retryable_error(exc) or attempt == MAX_ATTEMPTS:
                raise
        except Exception as exc:
            last_exc = exc
            if not _is_retryable_error(exc) or attempt == MAX_ATTEMPTS:
                raise

        time.sleep(BACKOFF_SECONDS * (2 ** (attempt - 1)))

    raise RuntimeError(f"LLM call failed after {MAX_ATTEMPTS} attempts: {last_exc}")
