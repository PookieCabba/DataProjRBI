"""Application configuration loaded from environment variables."""

from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv

# Modes that send rules questions to NotebookLM.
NOTEBOOK_MODES = ("notebook", "notebook_agent", "notebook_orchestrator")


@dataclass(frozen=True)
class Config:
    """Validated runtime configuration for nl2sql."""

    gemini_api_key: str
    llm_provider: str
    llm_model: str
    db_path: Path
    max_rows: int
    query_timeout_seconds: int
    embed_model: str = "BAAI/bge-small-en-v1.5"
    chroma_dir: Path = Path("data/circular/chroma")
    rag_top_k: int = 5
    rag_min_score: float = 0.55
    rag_candidates: int = 20
    rag_max_per_para: int = 2
    rag_hybrid: bool = False
    rag_rrf_dense_weight: int = 1
    rag_expand: bool = True
    rag_expand_max_words: int = 450
    rag_expand_min_score: float = 0.75
    llm_thinking_budget: int | None = None
    rag_answer_max_tokens: int = 3000
    cache_enabled: bool = True
    cache_max_entries: int = 100
    cache_ttl_seconds: int = 1800
    cache_backend: str = "memory"
    hazelcast_cluster_name: str = "dev"
    hazelcast_members: tuple[str, ...] = ("127.0.0.1:5701",)
    hazelcast_map_prefix: str = "nl2sql"
    llm_reasoning_effort: str | None = None
    answer_chunk_token_budget: int = 1800
    glossary_enabled: bool = True
    rules_mode: str = "rag"
    wiki_top_k: int = 3
    wiki_use_answers: bool = False
    notebooklm_bin: str = "~/nblm-test/bin/notebooklm"
    notebook_id: str = ""
    notebook_focused: bool = False
    llm_backup_provider: str = ""
    llm_backup_model: str = ""
    llm_backup_reasoning_effort: str | None = None
    llm_switch_reserve: int = 5
    llm_timeout_seconds: float | None = None
    llm_smart_models: bool = False
    llm_task: str = ""  # The kind of step a model call is for, see llm/models.py.
    llm_choice: str = ""  # The model the user picked in the web app.


def _parse_positive_int(name: str, raw_value: str) -> int:
    """Parse a positive integer environment variable with a clear error."""
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be an integer, got {raw_value!r}.") from exc
    if value <= 0:
        raise ValueError(f"Environment variable {name} must be > 0, got {value}.")
    return value


def _check_backup(backup: str, model: str, effort: str) -> None:
    """Raise ValueError if the backup AI service in .env cannot be used."""
    if not backup:
        return
    if backup not in ("groq", "nvidia"):
        raise ValueError(f"LLM_BACKUP_PROVIDER must be 'groq' or 'nvidia', got {backup!r}.")
    if not model:
        raise ValueError("LLM_BACKUP_PROVIDER needs LLM_BACKUP_MODEL in .env.")
    if effort and effort not in ("none", "low", "medium", "high"):
        raise ValueError(
            f"LLM_BACKUP_REASONING_EFFORT must be 'none', 'low', 'medium', or 'high', got {effort!r}."
        )
    key_name = f"{backup.upper()}_API_KEY"
    if not os.getenv(key_name, "").strip():
        raise ValueError(f"LLM_BACKUP_PROVIDER={backup} needs {key_name} in .env.")


def _parse_score(name: str, raw_value: str) -> float:
    """Parse a float score threshold in [0.0, 1.0]."""
    try:
        value = float(raw_value)
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be a float, got {raw_value!r}.") from exc
    if not (0.0 <= value <= 1.0):
        raise ValueError(f"Environment variable {name} must be between 0.0 and 1.0, got {value}.")
    return value


def load_config(env_path: str | Path | None = None) -> Config:
    """Load configuration from .env and environment variables.

    Raises:
        ValueError: If any required variable is missing or invalid.
    """
    load_dotenv(dotenv_path=env_path)

    llm_provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
    llm_model = os.getenv("LLM_MODEL", "").strip()
    gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip()
    db_path_raw = os.getenv("DB_PATH", "data/nl2sql.db").strip()
    max_rows_raw = os.getenv("MAX_ROWS", "500").strip()
    timeout_raw = os.getenv("QUERY_TIMEOUT_SECONDS", "10").strip()
    embed_model = os.getenv("EMBED_MODEL", "BAAI/bge-small-en-v1.5").strip() or "BAAI/bge-small-en-v1.5"
    chroma_dir_raw = os.getenv("CHROMA_DIR", "data/circular/chroma").strip() or "data/circular/chroma"
    rag_top_k_raw = os.getenv("RAG_TOP_K", "5").strip() or "5"
    rag_min_score_raw = os.getenv("RAG_MIN_SCORE", "0.55").strip() or "0.55"
    rag_candidates_raw = os.getenv("RAG_CANDIDATES", "20").strip() or "20"
    rag_max_per_para_raw = os.getenv("RAG_MAX_PER_PARA", "2").strip() or "2"
    rag_hybrid_raw = os.getenv("RAG_HYBRID", "false").strip().lower()
    rag_rrf_dense_weight_raw = os.getenv("RAG_RRF_DENSE_WEIGHT", "1").strip() or "1"
    rag_expand_raw = os.getenv("RAG_EXPAND", "true").strip().lower()
    rag_expand_max_words_raw = os.getenv("RAG_EXPAND_MAX_WORDS", "450").strip() or "450"
    rag_expand_min_score_raw = os.getenv("RAG_EXPAND_MIN_SCORE", "0.75").strip() or "0.75"
    llm_thinking_budget_raw = os.getenv("LLM_THINKING_BUDGET", "").strip()
    llm_reasoning_effort_raw = os.getenv("LLM_REASONING_EFFORT", "").strip().lower()
    if llm_reasoning_effort_raw and llm_reasoning_effort_raw not in ("none", "low", "medium", "high"):
        raise ValueError(
            f"Environment variable LLM_REASONING_EFFORT must be 'none', 'low', 'medium', or 'high', got {llm_reasoning_effort_raw!r}."
        )
    llm_reasoning_effort = llm_reasoning_effort_raw or None
    rag_answer_max_tokens_raw = os.getenv("RAG_ANSWER_MAX_TOKENS", "3000").strip() or "3000"
    answer_chunk_token_budget_raw = os.getenv("ANSWER_CHUNK_TOKEN_BUDGET", "1800").strip() or "1800"
    cache_enabled_raw = os.getenv("CACHE_ENABLED", "true").strip().lower()
    glossary_enabled_raw = os.getenv("GLOSSARY_ENABLED", "true").strip().lower()
    rules_mode = os.getenv("RULES_MODE", "wiki_rag").strip().lower() or "wiki_rag"
    if rules_mode not in ("rag", "wiki", "wiki_rag", *NOTEBOOK_MODES):
        raise ValueError(
            "Environment variable RULES_MODE must be 'rag', 'wiki', 'wiki_rag', "
            "'notebook', 'notebook_agent', or 'notebook_orchestrator', "
            f"got {rules_mode!r}."
        )
    notebook_id = os.getenv("NOTEBOOK_ID", "").strip()
    if rules_mode in NOTEBOOK_MODES and not notebook_id:
        raise ValueError(f"RULES_MODE={rules_mode} needs NOTEBOOK_ID in .env.")
    wiki_top_k_raw = os.getenv("WIKI_TOP_K", "3").strip() or "3"
    wiki_use_answers_raw = os.getenv("WIKI_USE_ANSWERS", "true").strip().lower()
    cache_max_entries_raw = os.getenv("CACHE_MAX_ENTRIES", "100").strip() or "100"
    cache_ttl_seconds_raw = os.getenv("CACHE_TTL_SECONDS", "1800").strip() or "1800"
    cache_backend = os.getenv("CACHE_BACKEND", "memory").strip().lower() or "memory"
    if cache_backend not in ("memory", "hazelcast"):
        raise ValueError(
            f"Environment variable CACHE_BACKEND must be 'memory' or 'hazelcast', got {cache_backend!r}."
        )
    hazelcast_cluster_name = os.getenv("HAZELCAST_CLUSTER_NAME", "dev").strip() or "dev"
    hazelcast_members_raw = os.getenv("HAZELCAST_MEMBERS", "127.0.0.1:5701").strip() or "127.0.0.1:5701"
    hazelcast_members = tuple(
        m.strip() for m in hazelcast_members_raw.split(",") if m.strip()
    ) or ("127.0.0.1:5701",)
    hazelcast_map_prefix = os.getenv("HAZELCAST_MAP_PREFIX", "nl2sql").strip() or "nl2sql"

    backup_provider = os.getenv("LLM_BACKUP_PROVIDER", "").strip().lower()
    if backup_provider == llm_provider:
        backup_provider = ""  # The backup must be another service: limits belong to the account, not the key.
    backup_model = os.getenv("LLM_BACKUP_MODEL", "").strip()
    backup_effort = os.getenv("LLM_BACKUP_REASONING_EFFORT", "").strip().lower()
    _check_backup(backup_provider, backup_model, backup_effort)

    missing: list[str] = []
    if not llm_model:
        missing.append("LLM_MODEL")
    if llm_provider in ("gemini", "gemini-flash", "gemini-lite") and not gemini_api_key:
        missing.append("GEMINI_API_KEY")
    if llm_provider == "groq" and not os.getenv("GROQ_API_KEY", "").strip():
        missing.append("GROQ_API_KEY")
    if llm_provider == "nvidia" and not os.getenv("NVIDIA_API_KEY", "").strip():
        missing.append("NVIDIA_API_KEY")
    if not db_path_raw:
        missing.append("DB_PATH")

    if missing:
        joined = ", ".join(missing)
        raise ValueError(
            f"Missing required environment variable(s): {joined}. "
            "Copy .env.example to .env and set the required values."
        )

    return Config(
        gemini_api_key=gemini_api_key,
        llm_provider=llm_provider,
        llm_model=llm_model,
        db_path=Path(db_path_raw),
        max_rows=_parse_positive_int("MAX_ROWS", max_rows_raw),
        query_timeout_seconds=_parse_positive_int("QUERY_TIMEOUT_SECONDS", timeout_raw),
        embed_model=embed_model,
        chroma_dir=Path(chroma_dir_raw),
        rag_top_k=_parse_positive_int("RAG_TOP_K", rag_top_k_raw),
        rag_min_score=_parse_score("RAG_MIN_SCORE", rag_min_score_raw),
        rag_candidates=_parse_positive_int("RAG_CANDIDATES", rag_candidates_raw),
        rag_max_per_para=_parse_positive_int("RAG_MAX_PER_PARA", rag_max_per_para_raw),
        rag_hybrid=rag_hybrid_raw in ("1", "true", "yes", "on"),
        rag_rrf_dense_weight=_parse_positive_int("RAG_RRF_DENSE_WEIGHT", rag_rrf_dense_weight_raw),
        rag_expand=rag_expand_raw in ("1", "true", "yes", "on"),
        rag_expand_max_words=_parse_positive_int("RAG_EXPAND_MAX_WORDS", rag_expand_max_words_raw),
        rag_expand_min_score=_parse_score("RAG_EXPAND_MIN_SCORE", rag_expand_min_score_raw),
        llm_thinking_budget=int(llm_thinking_budget_raw) if llm_thinking_budget_raw else None,
        rag_answer_max_tokens=_parse_positive_int("RAG_ANSWER_MAX_TOKENS", rag_answer_max_tokens_raw),
        cache_enabled=cache_enabled_raw in ("1", "true", "yes", "on"),
        cache_max_entries=_parse_positive_int("CACHE_MAX_ENTRIES", cache_max_entries_raw),
        cache_ttl_seconds=_parse_positive_int("CACHE_TTL_SECONDS", cache_ttl_seconds_raw),
        cache_backend=cache_backend,
        hazelcast_cluster_name=hazelcast_cluster_name,
        hazelcast_members=hazelcast_members,
        hazelcast_map_prefix=hazelcast_map_prefix,
        llm_reasoning_effort=llm_reasoning_effort,
        answer_chunk_token_budget=_parse_positive_int(
            "ANSWER_CHUNK_TOKEN_BUDGET", answer_chunk_token_budget_raw
        ),
        glossary_enabled=glossary_enabled_raw in ("1", "true", "yes", "on"),
        rules_mode=rules_mode,
        wiki_top_k=_parse_positive_int("WIKI_TOP_K", wiki_top_k_raw),
        wiki_use_answers=wiki_use_answers_raw in ("1", "true", "yes", "on"),
        notebooklm_bin=os.getenv("NOTEBOOKLM_BIN", "").strip() or "~/nblm-test/bin/notebooklm",
        notebook_id=notebook_id,
        notebook_focused=os.getenv("NOTEBOOK_FOCUSED", "").strip().lower() in ("1", "true", "yes", "on"),
        llm_backup_provider=backup_provider,
        llm_backup_model=backup_model,
        llm_backup_reasoning_effort=backup_effort or None,
        llm_switch_reserve=_parse_positive_int(
            "LLM_SWITCH_RESERVE", os.getenv("LLM_SWITCH_RESERVE", "").strip() or "5"
        ),
        llm_smart_models=os.getenv("LLM_SMART_MODELS", "").strip().lower() in ("1", "true", "yes", "on"),
    )

