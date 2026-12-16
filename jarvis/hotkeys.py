from __future__ import annotations

import ctypes
import re
import threading
from ctypes import wintypes
from typing import Callable


WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

MODIFIERS = {
    "alt": MOD_ALT,
    "ctrl": MOD_CONTROL,
    "control": MOD_CONTROL,
    "shift": MOD_SHIFT,
    "win": MOD_WIN,
    "meta": MOD_WIN,
    "super": MOD_WIN,
}
KEYS = {
    "backspace": 0x08,
    "tab": 0x09,
    "enter": 0x0D,
    "return": 0x0D,
    "esc": 0x1B,
    "escape": 0x1B,
    "space": 0x20,
    "pageup": 0x21,
    "pgup": 0x21,
    "pagedown": 0x22,
    "pgdown": 0x22,
    "end": 0x23,
    "home": 0x24,
    "left": 0x25,
    "up": 0x26,
    "right": 0x27,
    "down": 0x28,
    "insert": 0x2D,
    "ins": 0x2D,
    "delete": 0x2E,
    "del": 0x2E,
    "plus": 0xBB,
    "minus": 0xBD,
    "comma": 0xBC,
    "period": 0xBE,
    "slash": 0xBF,
    "semicolon": 0xBA,
}


def parse_hotkey(value: str) -> tuple[int, int]:
    parts = [part.strip().lower() for part in value.split("+") if part.strip()]
    if len(parts) < 2:
        raise ValueError("Use a modifier and a key, for example Ctrl+End.")
    modifiers = 0
    key_names = []
    for part in parts:
        if part in MODIFIERS:
            modifiers |= MODIFIERS[part]
        else:
            key_names.append(part)
    if len(key_names) != 1:
        raise ValueError("Choose exactly one non-modifier key.")
    if not modifiers & (MOD_CONTROL | MOD_ALT | MOD_WIN):
        raise ValueError("Include Ctrl, Alt or Win in the shortcut.")
    key_name = key_names[0]
    function_key = re.fullmatch(r"f([1-9]|1[0-9]|2[0-4])", key_name)
    if function_key:
        key = 0x70 + int(function_key.group(1)) - 1
    elif len(key_name) == 1 and key_name.isalnum():
        key = ord(key_name.upper())
    elif key_name in KEYS:
        key = KEYS[key_name]
    else:
        raise ValueError(f"Unsupported shortcut key: {key_name}")
    return modifiers | MOD_NOREPEAT, key


class GlobalHotkeys:
    def __init__(self, toggle: Callable[[], None], emergency_stop: Callable[[], None]) -> None:
        self._toggle = toggle
        self._stop = emergency_stop
        self._thread: threading.Thread | None = None
        self._thread_id: int | None = None
        self._ready = threading.Event()
        self._stop_requested = threading.Event()
        self._error: str | None = None
        self._bindings = []

    def start(self, toggle_hotkey: str = "Ctrl+End", emergency_hotkey: str = "Ctrl+Shift+End") -> None:
        bindings = [
            (1, *parse_hotkey(toggle_hotkey)),
            (2, *parse_hotkey(emergency_hotkey)),
        ]
        if bindings[0][1:] == bindings[1][1:]:
            raise ValueError("The HUD and Emergency Stop shortcuts must be different.")
        self.stop()
        self._bindings = bindings
        self._ready.clear()
        self._stop_requested.clear()
        self._error = None
        self._thread = threading.Thread(target=self._listen, name="jarvis-global-hotkeys", daemon=True)
        self._thread.start()
        if not self._ready.wait(5):
            self.stop()
            raise RuntimeError("Windows did not start the JARVIS global-hotkey listener.")
        if self._error:
            message = self._error
            self.stop()
            raise RuntimeError(message)

    def _listen(self) -> None:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._thread_id = kernel32.GetCurrentThreadId()
        registered = []
        message = wintypes.MSG()
        try:
            user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)
            for hotkey_id, modifiers, key in self._bindings:
                if not user32.RegisterHotKey(None, hotkey_id, modifiers, key):
                    error = ctypes.get_last_error()
                    raise OSError(error, f"Windows could not register a JARVIS hotkey (error {error}). It may be used by another app.")
                registered.append(hotkey_id)
            self._ready.set()
            while not self._stop_requested.is_set():
                result = user32.GetMessageW(ctypes.byref(message), None, 0, 0)
                if result in {0, -1}:
                    break
                if message.message != WM_HOTKEY:
                    continue
                if message.wParam == 1:
                    self._toggle()
                elif message.wParam == 2:
                    self._stop()
        except Exception as exc:
            self._error = f"{type(exc).__name__}: {exc}"
            self._ready.set()
        finally:
            for hotkey_id in registered:
                user32.UnregisterHotKey(None, hotkey_id)
            self._ready.set()

    def stop(self) -> None:
        self._stop_requested.set()
        thread = self._thread
        thread_id = self._thread_id
        if thread and thread.is_alive() and thread_id is not None:
            user32 = ctypes.WinDLL("user32", use_last_error=True)
            user32.PostThreadMessageW(thread_id, WM_QUIT, 0, 0)
        if thread and thread.is_alive() and thread is not threading.current_thread():
            thread.join(2)
        self._thread = None
        self._thread_id = None
