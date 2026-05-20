import json
import time
from pathlib import Path
from typing import Any
from config import MEMORY_FILE, HISTORY_FILE


def _load(path: Path) -> dict:
    if path.exists():
        try:
            return json.loads(path.read_text())
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def _save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, default=str))


def memory_read(key: str | None = None) -> str:
    store = _load(MEMORY_FILE)
    if key is None:
        if not store:
            return "Memory is empty."
        lines = [f"[{k}] {v['value']} (saved {v.get('timestamp', 'unknown')})"
                 for k, v in store.items()]
        return "\n".join(lines)
    entry = store.get(key)
    if entry is None:
        return f"No memory found for key '{key}'."
    return f"{key}: {entry['value']}"


def memory_write(key: str, value: str) -> str:
    store = _load(MEMORY_FILE)
    store[key] = {"value": value, "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")}
    _save(MEMORY_FILE, store)
    return f"Remembered: {key} = {value}"


def memory_delete(key: str) -> str:
    store = _load(MEMORY_FILE)
    if key not in store:
        return f"Key '{key}' not found in memory."
    del store[key]
    _save(MEMORY_FILE, store)
    return f"Deleted memory key: {key}"


def history_append(role: str, content: Any) -> None:
    history = _load(HISTORY_FILE)
    entries = history.get("messages", [])
    entries.append({
        "role": role,
        "content": content,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
    })
    # Keep last 100 turns to avoid unbounded growth
    if len(entries) > 100:
        entries = entries[-100:]
    history["messages"] = entries
    _save(HISTORY_FILE, history)


def history_load() -> list[dict]:
    history = _load(HISTORY_FILE)
    msgs = history.get("messages", [])
    # Strip timestamps before returning to API
    return [{"role": m["role"], "content": m["content"]} for m in msgs]
