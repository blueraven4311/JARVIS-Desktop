from __future__ import annotations

import subprocess
import threading
import time
import webbrowser
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

import pyautogui
import pygetwindow

from .models import ScreenAnalysis
from .screen import ScreenVision


pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.04


class AutomationStopped(RuntimeError):
    pass


class WindowsAutomation:
    def __init__(self) -> None:
        self.stop_event = threading.Event()
        self.active = False
        self._lock = threading.RLock()
        self._vision = ScreenVision()

    def stop(self) -> None:
        self.stop_event.set()
        with self._lock:
            self.active = False

    def reset(self) -> None:
        self.stop_event.clear()

    def _check(self) -> None:
        if self.stop_event.is_set():
            raise AutomationStopped("Automation stopped by the user.")

    def execute(
        self,
        actions: list[dict[str, Any]],
        status: Callable[[str], None] | None = None,
    ) -> list[str]:
        if not actions:
            raise ValueError("No automation actions were supplied.")
        self.reset()
        with self._lock:
            self.active = True
        messages = []
        try:
            for action in actions:
                self._check()
                kind = action.get("type", "")
                label = self._execute_one(action)
                messages.append(label)
                if status:
                    status(label)
            return messages
        finally:
            with self._lock:
                self.active = False

    def _execute_one(self, action: dict[str, Any]) -> str:
        kind = action.get("type", "")
        if kind == "move":
            x, y = self._point(action)
            pyautogui.moveTo(x, y, duration=min(float(action.get("duration", 0.2)), 2))
            return f"Moved pointer to {x}, {y}."
        if kind in {"click", "double_click", "right_click"}:
            x, y = self._point(action)
            self._verify_point(x, y)
            button = "right" if kind == "right_click" else "left"
            clicks = 2 if kind == "double_click" else 1
            pyautogui.click(x=x, y=y, clicks=clicks, interval=0.12, button=button)
            return f"{kind.replace('_', ' ').title()} at {x}, {y}."
        if kind == "click_text":
            target = str(action["text"])
            region = self._find_visible_text(target)
            x, y = region.centre()
            self._verify_point(x, y)
            pyautogui.click(x=x, y=y)
            return f"Clicked the verified visible text: {region.text}"
        if kind == "scroll":
            amount = int(action.get("amount", -500))
            amount = max(-2000, min(2000, amount))
            if "x" in action and "y" in action:
                x, y = self._point(action)
                pyautogui.moveTo(x, y)
            pyautogui.scroll(amount)
            return f"Scrolled {amount}."
        if kind == "type":
            text = str(action.get("text", ""))
            for index in range(0, len(text), 20):
                self._check()
                pyautogui.write(text[index : index + 20], interval=0.015)
            return f"Typed {len(text)} characters."
        if kind == "hotkey":
            keys = [str(key).lower() for key in action.get("keys", [])]
            if not keys or len(keys) > 4:
                raise ValueError("A hotkey needs between one and four keys.")
            pyautogui.hotkey(*keys)
            return "Pressed " + "+".join(keys) + "."
        if kind == "key":
            key = str(action.get("key", "")).lower()
            if key not in pyautogui.KEYBOARD_KEYS:
                raise ValueError(f"Unsupported key: {key}")
            pyautogui.press(key)
            return f"Pressed {key}."
        if kind == "wait":
            duration = min(max(float(action.get("seconds", 0.5)), 0), 10)
            end = time.monotonic() + duration
            while time.monotonic() < end:
                self._check()
                time.sleep(0.05)
            return f"Waited {duration:.1f} seconds."
        if kind == "open_url":
            url = str(action.get("url", ""))
            parsed = urlparse(url if "://" in url else "https://" + url)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                raise ValueError("A valid HTTP or HTTPS URL is required.")
            webbrowser.open(parsed.geturl())
            return f"Opened {parsed.geturl()} in the default browser."
        if kind == "launch":
            target = str(action.get("target", "")).strip()
            if not target or not Path(target).is_file():
                raise ValueError("Launch requires the full path to an existing executable or file.")
            subprocess.Popen([target], shell=False)
            return f"Launched {target}."
        if kind == "activate_window":
            title = str(action.get("title", "")).casefold()
            matches = [window for window in pygetwindow.getAllWindows() if title in window.title.casefold()]
            if not matches:
                raise ValueError(f"No visible window contains: {title}")
            matches[0].activate()
            return f"Activated {matches[0].title}."
        raise ValueError(f"Unsupported automation action: {kind}")

    def _point(self, action: dict[str, Any]) -> tuple[int, int]:
        return int(action["x"]), int(action["y"])

    def _verify_point(self, x: int, y: int) -> None:
        width, height = pyautogui.size()
        if not (0 <= x < width and 0 <= y < height):
            raise ValueError(f"Refusing to click outside the primary display: {x}, {y}")

    def _find_visible_text(self, target: str) -> Any:
        if not target.strip():
            raise ValueError("Visible text to click cannot be empty.")
        analysis: ScreenAnalysis = self._vision.scan(active_only=True)
        target = target.casefold().strip()
        exact = [region for region in analysis.regions if region.text.casefold().strip() == target]
        partial = [region for region in analysis.regions if target in region.text.casefold()]
        matches = exact or partial
        if not matches:
            raise ValueError(f"The text was not found in a fresh screen scan: {target}")
        if len(matches) > 1:
            raise ValueError(f"The text is ambiguous ({len(matches)} matches); use coordinates instead.")
        return matches[0]
