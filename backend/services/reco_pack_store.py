"""
Session store: persists browsing events AND morphology body type per session.

File format (static/reco/session_events.json):
{
  "<session_id>": {
    "events": [...],
    "body_type": "hourglass" | null,
    "body_confidence": 0.87 | null,
    "body_set_at": "<iso>" | null
  }
}

Backward compat: if a session value is a bare list (legacy format),
it is migrated to the new dict shape on first read.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

_LOCK = Lock()
_MAX_EVENTS = 100


def _store_path() -> Path:
    static_dir = os.getenv("STATIC_DIR", "./static")
    return Path(static_dir) / "reco" / "session_events.json"


def _load_all() -> dict:
    path = _store_path()
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8-sig") as f:
        raw = json.load(f)
    # Migrate legacy bare-list sessions
    migrated = {}
    for sid, val in raw.items():
        if isinstance(val, list):
            migrated[sid] = {"events": val, "body_type": None, "body_confidence": None, "body_set_at": None}
        else:
            migrated[sid] = val
    return migrated


def _save_all(data: dict) -> None:
    path = _store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=True)


def _default_session() -> dict:
    return {"events": [], "body_type": None, "body_confidence": None, "body_set_at": None}


def add_event(session_id: str, product_id: str, event_type: str) -> dict:
    payload = {"product_id": product_id, "event_type": event_type, "ts": datetime.now(timezone.utc).isoformat()}
    with _LOCK:
        data = _load_all()
        sess = data.get(session_id, _default_session())
        if isinstance(sess, list):
            sess = {"events": sess, "body_type": None, "body_confidence": None, "body_set_at": None}
        sess["events"] = (sess.get("events") or [])[-_MAX_EVENTS + 1:] + [payload]
        data[session_id] = sess
        _save_all(data)
    return payload


def get_events(session_id: str) -> list[dict]:
    with _LOCK:
        data = _load_all()
        sess = data.get(session_id, {})
        if isinstance(sess, list):
            return list(sess)
        return list(sess.get("events") or [])


def save_body_type(session_id: str, body_type: str, confidence: float) -> None:
    with _LOCK:
        data = _load_all()
        sess = data.get(session_id, _default_session())
        if isinstance(sess, list):
            sess = {"events": sess, "body_type": None, "body_confidence": None, "body_set_at": None}
        sess["body_type"] = body_type
        sess["body_confidence"] = confidence
        sess["body_set_at"] = datetime.now(timezone.utc).isoformat()
        data[session_id] = sess
        _save_all(data)


def get_body_type(session_id: str) -> tuple[str | None, float]:
    with _LOCK:
        data = _load_all()
        sess = data.get(session_id, {})
        if isinstance(sess, list):
            return None, 0.0
        return sess.get("body_type"), float(sess.get("body_confidence") or 0.0)
