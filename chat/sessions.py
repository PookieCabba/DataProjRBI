"""Thread-safe in-memory session store for chat history (no disk persistence)."""

from collections import OrderedDict
import threading
from typing import Any

MAX_TURNS_PER_SESSION = 20
MAX_SESSIONS = 100

_lock = threading.Lock()
_sessions: OrderedDict[str, list[dict[str, Any]]] = OrderedDict()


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
        if session_id in _sessions:
            _sessions.move_to_end(session_id)
        else:
            _sessions[session_id] = []
            while len(_sessions) > MAX_SESSIONS:
                _sessions.popitem(last=False)

        turns = _sessions[session_id]
        turns.append({"role": "user", "content": user_message})
        turns.append({"role": "assistant", "content": answer_text, "route": route})
        if len(turns) > MAX_TURNS_PER_SESSION:
            _sessions[session_id] = turns[-MAX_TURNS_PER_SESSION:]


def reset_session(session_id: str) -> bool:
    """Clear stored history for ``session_id``; return True if it existed."""
    with _lock:
        return _sessions.pop(session_id, None) is not None


def clear_all() -> None:
    """Clear all in-memory sessions (useful for tests)."""
    with _lock:
        _sessions.clear()

