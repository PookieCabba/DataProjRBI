"""Thread-safe in-memory session store for chat history, compact context, and data state."""

from collections import OrderedDict
import threading
from typing import Any

from chat.context import CONTEXT_TURNS, SessionContext, update_session_context
from chat.state import DataSessionState

MAX_TURNS_PER_SESSION = 20
MAX_SESSIONS = 100
MAX_SAVABLE_ANSWERS = 20

_lock = threading.Lock()
_sessions: OrderedDict[str, list[dict[str, Any]]] = OrderedDict()
_data_states: dict[str, DataSessionState] = {}
_contexts: dict[str, SessionContext] = {}
_savable_answers: dict[str, OrderedDict[str, dict[str, Any]]] = {}


def _touch_session(session_id: str) -> None:
    """Ensure ``session_id`` exists in ``_sessions`` and evict oldest if needed."""
    if session_id in _sessions:
        _sessions.move_to_end(session_id)
        return
    _sessions[session_id] = []
    _contexts[session_id] = SessionContext()
    while len(_sessions) > MAX_SESSIONS:
        evicted_sid, _ = _sessions.popitem(last=False)
        _data_states.pop(evicted_sid, None)
        _contexts.pop(evicted_sid, None)
        _savable_answers.pop(evicted_sid, None)


def get_history(session_id: str) -> list[dict[str, Any]]:
    """Return a copy of the conversation turns for ``session_id``."""
    with _lock:
        turns = _sessions.get(session_id, [])
        return [dict(t) for t in turns]


def append_turn(
    session_id: str,
    user_message: str,
    route: str,
    answer_text: str,
) -> None:
    """Append a user + assistant turn to ``session_id``, capping turns and sessions."""
    with _lock:
        _touch_session(session_id)
        turns = _sessions[session_id]
        turns.append({"role": "user", "content": user_message})
        turns.append({"role": "assistant", "content": answer_text, "route": route})
        if len(turns) > MAX_TURNS_PER_SESSION:
            _sessions[session_id] = turns[-MAX_TURNS_PER_SESSION:]


def get_context(session_id: str) -> SessionContext:
    """Return a copy of the compact ``SessionContext`` for ``session_id``."""
    with _lock:
        ctx = _contexts.get(session_id)
        return ctx.copy() if ctx is not None else SessionContext()


def update_context(
    session_id: str,
    user_message: str,
    standalone_question: str,
    route: str,
    answer_text: str,
    cited_paras: list[str] | None = None,
    coverage: str = "full",
    sql: str | None = None,
    is_new_topic: bool = False,
    max_turns: int = CONTEXT_TURNS,
) -> SessionContext:
    """Update and return a copy of ``SessionContext`` for ``session_id``."""
    with _lock:
        _touch_session(session_id)
        ctx = _contexts.setdefault(session_id, SessionContext())
        update_session_context(
            ctx=ctx,
            user_message=user_message,
            standalone_question=standalone_question,
            route=route,
            answer_text=answer_text,
            cited_paras=cited_paras,
            coverage=coverage,
            sql=sql,
            is_new_topic=is_new_topic,
            max_turns=max_turns,
        )
        return ctx.copy()


def set_last_data_state(session_id: str, state: DataSessionState) -> None:
    """Store the latest data answer state for ``session_id``."""
    with _lock:
        _touch_session(session_id)
        _data_states[session_id] = state


def get_last_data_state(session_id: str) -> DataSessionState | None:
    """Return the latest stored ``DataSessionState`` for ``session_id``, if any."""
    with _lock:
        return _data_states.get(session_id)


def add_savable_answer(session_id: str, question: str, record: dict[str, Any]) -> None:
    """Remember a rules answer that the user may file into the wiki (newest 20 per session)."""
    with _lock:
        _touch_session(session_id)
        answers = _savable_answers.setdefault(session_id, OrderedDict())
        answers[question] = dict(record)
        answers.move_to_end(question)
        while len(answers) > MAX_SAVABLE_ANSWERS:
            answers.popitem(last=False)


def get_savable_answer(session_id: str, question: str) -> dict[str, Any] | None:
    """Return the remembered rules answer for ``question`` in ``session_id``, if any."""
    with _lock:
        record = _savable_answers.get(session_id, {}).get(question)
        return dict(record) if record is not None else None


def reset_session(session_id: str) -> bool:
    """Clear stored history, context, and data state for ``session_id``."""
    with _lock:
        existed = _sessions.pop(session_id, None) is not None
        state_existed = _data_states.pop(session_id, None) is not None
        ctx_existed = _contexts.pop(session_id, None) is not None
        _savable_answers.pop(session_id, None)
        return existed or state_existed or ctx_existed


def clear_all() -> None:
    """Clear all in-memory sessions, contexts, and data states (useful for tests)."""
    with _lock:
        _sessions.clear()
        _data_states.clear()
        _contexts.clear()
        _savable_answers.clear()
