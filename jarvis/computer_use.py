from __future__ import annotations

import queue
import re
import threading
import time
from typing import Any, Callable

import pyautogui

from .automation import AutomationStopped, WindowsAutomation
from .brain import Brain
from .models import ScreenAnalysis


class SafetyBlock(RuntimeError):
    pass


class ComputerUseSession:
    SPEEDS = {
        "deliberate": {"steps": 8, "pause": 1.0, "fast_model": False},
        "balanced": {"steps": 10, "pause": 0.45, "fast_model": True},
        "fast": {"steps": 12, "pause": 0.15, "fast_model": True},
    }
    ALLOWED_ACTIONS = {
        "click_text", "type", "hotkey", "key", "scroll", "wait", "open_url", "activate_window",
    }
    SENSITIVE_TEXT = re.compile(
        r"\b(send|submit|delete|remove|purchase|pay|publish|post|share|confirm|accept|agree|download|install)\b",
        re.IGNORECASE,
    )

    def __init__(
        self,
        brain: Brain,
        automation: WindowsAutomation,
        scan: Callable[..., ScreenAnalysis],
        speed: str,
        require_approval: bool,
        mouse_override: bool,
        homework_guard: Callable[[str], bool],
        on_status: Callable[[str], None],
        on_scan: Callable[[ScreenAnalysis], None],
        on_approval: Callable[[str], None],
        before_capture: Callable[[], None] | None = None,
        after_capture: Callable[[], None] | None = None,
    ) -> None:
        self.brain = brain
        self.automation = automation
        self.scan = scan
        self.speed = speed if speed in self.SPEEDS else "balanced"
        self.require_approval = require_approval
        self.mouse_override = mouse_override
        self.homework_guard = homework_guard
        self.on_status = on_status
        self.on_scan = on_scan
        self.on_approval = on_approval
        self.before_capture = before_capture or (lambda: None)
        self.after_capture = after_capture or (lambda: None)
        self._active = True
        self._cancel = threading.Event()
        self._steering: queue.Queue[str] = queue.Queue()
        self._approval_event = threading.Event()
        self._approval_result = False
        self._awaiting_approval = False
        self._pointer_lock = threading.Lock()
        self._automation_active = False
        self._expected_pointer = pyautogui.position()
        self._cancel_message = "Computer use stopped by the user."

    @property
    def active(self) -> bool:
        return self._active

    def steer(self, message: str) -> None:
        if self._active and message.strip():
            self._steering.put(message.strip())

    def approve(self, approved: bool) -> None:
        if not self._awaiting_approval:
            return
        self._approval_result = approved
        self._approval_event.set()

    def cancel(self, message: str = "Computer use stopped by the user.") -> None:
        self._cancel_message = message
        self._cancel.set()
        self._approval_event.set()
        self.automation.stop()
        self.brain.cancel()

    def _check_cancel(self) -> None:
        if self._cancel.is_set():
            raise AutomationStopped(self._cancel_message)

    def _report(self, message: str) -> None:
        self.on_status(message)

    def _fresh_scan(self) -> ScreenAnalysis:
        self._check_cancel()
        self._report("Scanning the live screen")
        self.before_capture()
        try:
            return self.scan(after_capture=self.after_capture, active_only=True)
        except Exception:
            self.after_capture()
            raise

    def _watch_pointer(self) -> None:
        while self._active and not self._cancel.wait(0.04):
            with self._pointer_lock:
                if self._automation_active:
                    continue
                expected = self._expected_pointer
            if pyautogui.position() != expected:
                self.cancel("Computer use stopped because you moved the mouse.")
                return

    def _validate_action(self, action: dict[str, Any], screen: ScreenAnalysis) -> str | None:
        kind = action.get("type", "")
        if kind not in self.ALLOWED_ACTIONS:
            raise ValueError(f"Unsupported computer-use action: {kind}")
        if kind == "click_text":
            target = str(action.get("text", "")).strip()
            if not target:
                raise ValueError("The click target was empty.")
            if self.homework_guard(target):
                raise SafetyBlock("Assessed-homework answers and submission controls remain under your control.")
            folded = target.casefold()
            exact = [region for region in screen.regions if region.text.casefold().strip() == folded]
            partial = [region for region in screen.regions if folded in region.text.casefold()]
            matches = exact or partial
            if not matches:
                raise ValueError(f"The planned target is not visible in the fresh scan: {target}")
            if len(matches) > 1:
                raise ValueError(f"The planned target is ambiguous: {target}")
            if self.SENSITIVE_TEXT.search(target):
                return f"Approve clicking ‘{target}’? This may submit, send, delete, download, or change something."
        if kind == "type" and re.search(r"\b(password|passcode|security code|api key|token)\b", screen.all_text, re.IGNORECASE):
            raise SafetyBlock("Typing into a possible password or secret field is blocked.")
        keys = []
        if kind == "hotkey":
            keys = [str(key).casefold() for key in action.get("keys", [])]
        elif kind == "key":
            keys = [str(action.get("key", "")).casefold()]
        if "enter" in keys:
            return "Approve pressing Enter? It may submit or send the current content."
        if any(keys == combination for combination in (["alt", "f4"], ["shift", "delete"], ["ctrl", "shift", "delete"])):
            return f"Approve the potentially destructive shortcut {'+'.join(keys)}?"
        return None

    def _wait_for_approval(self, reason: str) -> bool:
        if not self.require_approval:
            return True
        self._awaiting_approval = True
        self._approval_result = False
        self._approval_event.clear()
        self.on_approval(reason)
        self._report("Waiting for your approval")
        try:
            while not self._approval_event.wait(0.1):
                self._check_cancel()
            self._check_cancel()
            return self._approval_result
        finally:
            self._awaiting_approval = False

    def run(self, task: str) -> str:
        settings = self.SPEEDS[self.speed]
        history: list[str] = []
        if self.mouse_override:
            threading.Thread(target=self._watch_pointer, daemon=True).start()
        self._report(f"Live computer use started in {self.speed} mode")
        try:
            for step in range(1, settings["steps"] + 1):
                self._check_cancel()
                screen = self._fresh_scan()
                self.on_scan(screen)
                steering = []
                while not self._steering.empty():
                    try:
                        steering.append(self._steering.get_nowait())
                    except queue.Empty:
                        break
                self._report(f"Step {step}: deciding the next safe action")
                decision = self.brain.plan_computer_action(
                    task,
                    screen,
                    history,
                    steering,
                    fast=settings["fast_model"],
                )
                self._check_cancel()
                status = decision.get("status")
                if status == "done":
                    summary = str(decision.get("summary", "Task completed."))
                    self._report(summary)
                    return summary
                if status == "blocked":
                    summary = str(decision.get("summary", "The task needs your input."))
                    self._report(summary)
                    return summary
                action = decision["action"]
                try:
                    approval_reason = self._validate_action(action, screen)
                except ValueError as exc:
                    message = f"Rejected unsafe or stale plan: {exc}"
                    self._report(message)
                    history.append(message)
                    continue
                if approval_reason and not self._wait_for_approval(approval_reason):
                    self._report("Action denied; computer use stopped")
                    return "Action denied. No further automated input was performed."
                self._check_cancel()
                self._report(f"Step {step}: {decision.get('reason', action['type'])}")
                with self._pointer_lock:
                    self._automation_active = True
                try:
                    messages = self.automation.execute([action])
                finally:
                    with self._pointer_lock:
                        self._expected_pointer = pyautogui.position()
                        self._automation_active = False
                history.extend(messages)
                for message in messages:
                    self._report(message)
                deadline = time.monotonic() + settings["pause"]
                while time.monotonic() < deadline:
                    self._check_cancel()
                    time.sleep(0.04)
            message = f"Stopped after {settings['steps']} steps. Check the screen and tell me how to continue."
            self._report(message)
            return message
        except AutomationStopped as exc:
            self._report(str(exc))
            return str(exc)
        except SafetyBlock as exc:
            self._report(str(exc))
            return str(exc)
        except Exception as exc:
            message = self._cancel_message if self._cancel.is_set() else f"Computer use could not continue: {exc}"
            self._report(message)
            return message
        finally:
            self._active = False
            self._approval_event.set()
            with self._pointer_lock:
                self._automation_active = False
