"""The AI models the web app can use, and which one is tried first for each kind of step."""

from dataclasses import dataclass, replace
import os

from config import Config


@dataclass(frozen=True)
class Model:
    """One AI model. ``provider`` is also the id that the web app sends when the user picks it."""

    provider: str
    label: str
    model: str
    effort: str
    key_name: str


MODELS = {
    m.provider: m
    for m in (
        Model("groq", "GPT-OSS 120B (Groq)", "openai/gpt-oss-120b", "low", "GROQ_API_KEY"),
        Model("gemini-flash", "Gemini 3.8 Flash", "gemini-3.8-flash", "low", "GEMINI_API_KEY"),
        Model("gemini-lite", "Gemini 3.5 Flash-Lite", "gemini-3.5-flash-lite", "low", "GEMINI_API_KEY"),
        Model(
            "nvidia",
            "Nemotron 3.5 Super (NVIDIA)",
            "nvidia/nemotron-3.5-super-vl-120b-a12b",
            "none",
            "NVIDIA_API_KEY",
        ),
    )
}

# Steps where a mistake changes the answer use the model with the best test scores first.
_CAREFUL = ("groq", "gemini-flash", "nvidia", "gemini-lite")
# Short, easy steps use a light model first, which saves the calls of the best one.
_LIGHT = ("gemini-lite", "nvidia", "groq", "gemini-flash")

_ORDER = {
    "sort": _CAREFUL,  # Decide what kind of question it is.
    "explain": _LIGHT,  # Put the result table into words.
    "chart": _LIGHT,  # Choose a chart.
    "sql": _CAREFUL,  # Write the SQL query.
    "rules": _CAREFUL,  # Answer from the RBI Directions.
    "rules_data": _CAREFUL,  # Turn an RBI rule into a question for the table.
}


def for_task(cfg: Config | None, task: str) -> Config | None:
    """Mark a model call with the kind of step it is for."""
    return replace(cfg, llm_task=task) if cfg is not None else None


def available() -> list[Model]:
    """Return the models that have an API key in .env."""
    return [m for m in MODELS.values() if os.getenv(m.key_name, "").strip()]


def candidates(cfg: Config) -> list[Config]:
    """Return one configuration per usable model: the user's choice first, then the best for the step."""
    usable = {m.provider for m in available()}
    order = [cfg.llm_choice, *_ORDER.get(cfg.llm_task, _CAREFUL)]
    return [
        replace(
            cfg,
            llm_provider=name,
            llm_model=MODELS[name].model,
            llm_reasoning_effort=MODELS[name].effort,
        )
        for name in dict.fromkeys(order)
        if name in usable
    ]
