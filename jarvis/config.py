from __future__ import annotations

import json
import os
import shutil
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import keyring
import pytesseract


APP_NAME = "JARVIS"
PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("APPDATA", Path.home())) / APP_NAME
OUTPUT_DIR = Path.home() / "Documents" / APP_NAME
CAPTURE_DIR = DATA_DIR / "captures"
SETTINGS_PATH = DATA_DIR / "settings.json"

for directory in (DATA_DIR, OUTPUT_DIR, CAPTURE_DIR):
    directory.mkdir(parents=True, exist_ok=True)


@dataclass
class Settings:
    ai_provider: str = "ollama"
    ai_base_url: str = "http://localhost:11434"
    ai_model: str = "llama3.2:3b"
    fast_model: str = "llama3.2:3b"
    smart_routing: bool = True
    scan_interval: float = 3.0
    opacity: float = 0.88
    hud_scale: float = 1.0
    voice_enabled: bool = True
    microphone_enabled: bool = False
    voice_engine: str = "neural"
    neural_voice: str = "en-GB-OliverNeural"
    persona: str = "jarvis"
    conversation_mode: bool = False
    save_captures: bool = False
    automation_approval: bool = True
    computer_speed: str = "balanced"
    computer_mouse_override: bool = True
    tesseract_path: str = ""
    window_x: int = -1
    window_y: int = -1
    window_width: int = 1180
    window_height: int = 600
    overlay_enabled: bool = True
    accent_colour: str = "#18DEF2"
    hotkey_toggle: str = "Ctrl+End"
    hotkey_stop: str = "Ctrl+Shift+End"
    animations_enabled: bool = True
    panel_geometries: dict = field(default_factory=dict)


class ConfigManager:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.settings = self._load()

    def _load(self) -> Settings:
        if not SETTINGS_PATH.exists():
            return Settings()
        try:
            values = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            allowed = Settings.__dataclass_fields__.keys()
            return Settings(**{key: value for key, value in values.items() if key in allowed})
        except (OSError, ValueError, TypeError):
            return Settings()

    def save(self, **updates: Any) -> Settings:
        with self._lock:
            for key, value in updates.items():
                if key in Settings.__dataclass_fields__:
                    setattr(self.settings, key, value)
            SETTINGS_PATH.write_text(
                json.dumps(asdict(self.settings), indent=2), encoding="utf-8"
            )
            return self.settings

    def set_api_key(self, key: str) -> None:
        if key:
            keyring.set_password(APP_NAME, "ai_api_key", key)
        else:
            try:
                keyring.delete_password(APP_NAME, "ai_api_key")
            except keyring.errors.PasswordDeleteError:
                pass

    def get_api_key(self) -> str:
        return keyring.get_password(APP_NAME, "ai_api_key") or ""


def find_tesseract() -> str:
    configured = config.settings.tesseract_path
    candidates = [
        configured,
        shutil.which("tesseract") or "",
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Tesseract-OCR" / "tesseract.exe"),
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            pytesseract.pytesseract.tesseract_cmd = candidate
            return candidate
    return ""


config = ConfigManager()
find_tesseract()
