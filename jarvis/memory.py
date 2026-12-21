from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import DATA_DIR


class Memory:
    def __init__(self) -> None:
        self.path = DATA_DIR / "memory.json"
        self._lock = threading.RLock()
        self.data = self._load()

    def _load(self) -> dict[str, Any]:
        if self.path.exists():
            try:
                value = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(value, dict):
                    value.setdefault("messages", [])
                    value.setdefault("preferences", {})
                    value.setdefault("sessions", {})
                    value.setdefault("layouts", {})
                    return value
            except (OSError, ValueError):
                pass
        return {"messages": [], "preferences": {}, "sessions": {}, "layouts": {}}

    def _save(self) -> None:
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        temporary.replace(self.path)

    def add_message(self, role: str, content: str) -> None:
        with self._lock:
            self.data["messages"].append(
                {
                    "role": role,
                    "content": content,
                    "time": datetime.now(timezone.utc).isoformat(),
                }
            )
            self.data["messages"] = self.data["messages"][-200:]
            self._save()

    def start_new_session(self) -> None:
        with self._lock:
            messages = self.data["messages"]
            if messages:
                session_id = datetime.now(timezone.utc).strftime("session-%Y%m%d-%H%M%S")
                self.data["sessions"][session_id] = {"messages": messages}
                self.data["sessions"] = dict(list(self.data["sessions"].items())[-20:])
            self.data["messages"] = []
            self._save()

    def recent_messages(self, limit: int = 16) -> list[dict[str, str]]:
        with self._lock:
            return [
                {"role": item["role"], "content": item["content"]}
                for item in self.data["messages"][-limit:]
                if item.get("role") in {"user", "assistant", "system"}
            ]

    def set_preference(self, key: str, value: Any) -> None:
        with self._lock:
            self.data["preferences"][key] = value
            self._save()

    def save_session(self, session_id: str, value: dict[str, Any]) -> None:
        with self._lock:
            self.data["sessions"][session_id] = value
            self.data["sessions"] = dict(list(self.data["sessions"].items())[-20:])
            self._save()

    def remember_layout(self, host: str, layout: dict[str, Any]) -> None:
        if not host:
            return
        with self._lock:
            self.data["layouts"][host] = layout
            self._save()

    def recalled_layout(self, host: str) -> dict[str, Any]:
        with self._lock:
            return dict(self.data["layouts"].get(host, {}))
