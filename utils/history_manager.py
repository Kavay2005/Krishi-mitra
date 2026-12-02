"""
history_manager.py  —  Persistent chat sessions stored as JSON files.

Storage:  data/history/<session_id>.json

Each session file:
{
  "id":         "ab12cd34",
  "title":      "Rice varieties in Punjab",
  "created_at": "2025-07-01T10:30:00",
  "updated_at": "2025-07-01T11:05:00",
  "messages": [
    {
      "role":      "user",
      "content":   "Best rice variety for Punjab?",
      "timestamp": "2025-07-01T10:30:01",
      "meta":      {}
    },
    ...
  ]
}
"""

import os, json, uuid
from datetime import datetime

BASE_DIR    = os.path.dirname(os.path.dirname(__file__))
HISTORY_DIR = os.path.join(BASE_DIR, "data", "history")
os.makedirs(HISTORY_DIR, exist_ok=True)


# ── Internal helpers ──────────────────────────────────────────────────────────

def _path(session_id: str) -> str:
    return os.path.join(HISTORY_DIR, f"{session_id}.json")


def _now() -> str:
    return datetime.now().isoformat()


def _auto_title(messages: list[dict]) -> str:
    """Generate title from first user message."""
    for m in messages:
        if m.get("role") == "user":
            text = m.get("content", "New Chat")
            return (text[:48] + "…") if len(text) > 48 else text
    return "New Chat"


# ── Public API ────────────────────────────────────────────────────────────────

def new_session() -> str:
    """Create a fresh session ID (8 hex chars)."""
    return uuid.uuid4().hex[:8]


def load_session(session_id: str) -> dict:
    """
    Load a session from disk.
    Returns a blank session dict if the file doesn't exist yet.
    """
    p = _path(session_id)
    if not os.path.exists(p):
        return {
            "id":         session_id,
            "title":      "New Chat",
            "created_at": _now(),
            "updated_at": _now(),
            "messages":   [],
        }
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def save_session(session_id: str, messages: list[dict], title: str = "") -> None:
    """Persist a session. Auto-generates title if not supplied."""
    session = load_session(session_id)
    session["messages"]   = messages
    session["updated_at"] = _now()
    session["title"]      = title or _auto_title(messages) or session.get("title", "New Chat")
    with open(_path(session_id), "w", encoding="utf-8") as f:
        json.dump(session, f, ensure_ascii=False, indent=2)


def list_sessions() -> list[dict]:
    """
    Return all saved sessions sorted newest-first.
    Each entry: {id, title, created_at, updated_at, msg_count}
    """
    sessions = []
    for fname in os.listdir(HISTORY_DIR):
        if not fname.endswith(".json"):
            continue
        try:
            with open(os.path.join(HISTORY_DIR, fname), "r", encoding="utf-8") as f:
                s = json.load(f)
            sessions.append({
                "id":         s.get("id",         fname[:-5]),
                "title":      s.get("title",       "Untitled"),
                "created_at": s.get("created_at",  ""),
                "updated_at": s.get("updated_at",  s.get("created_at", "")),
                "msg_count":  len(s.get("messages", [])),
            })
        except Exception:
            continue
    return sorted(sessions, key=lambda x: x.get("updated_at", ""), reverse=True)


def delete_session(session_id: str) -> bool:
    """Delete a session file. Returns True if deleted."""
    p = _path(session_id)
    if os.path.exists(p):
        os.remove(p)
        return True
    return False


def append_message(
    session_id: str,
    role: str,
    content: str,
    meta: dict | None = None,
) -> None:
    """Append one message to a session and save immediately."""
    session  = load_session(session_id)
    messages = session.get("messages", [])
    entry    = {
        "role":      role,
        "content":   content,
        "timestamp": _now(),
    }
    if meta:
        # strip non-serialisable objects (e.g. raw weather dict)
        safe_meta = {
            k: v for k, v in meta.items()
            if k not in ("source_chunks", "weather", "mandi")
            and isinstance(v, (str, int, float, bool, type(None)))
        }
        entry["meta"] = safe_meta
    messages.append(entry)
    save_session(session_id, messages)


def format_timestamp(iso: str) -> str:
    """Convert ISO timestamp to human-readable string."""
    try:
        return datetime.fromisoformat(iso).strftime("%d %b %H:%M")
    except Exception:
        return iso[:16] if iso else ""
