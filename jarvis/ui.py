from __future__ import annotations

import ctypes
import html
import os
import re
import time
from typing import Callable

from PySide6.QtCore import QEasingCurve, QObject, QPropertyAnimation, QRect, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from .config import OUTPUT_DIR, config
from .diagnostics_dialog import DiagnosticsDialog
from .hotkeys import GlobalHotkeys
from .hud_widgets import DesktopOverlay, HudPanel, Waveform
from .models import ResearchResult, ScreenAnalysis
from .service import AssistantService
from .settings_dialog import SettingsDialog
from .visualizer import Visualizer
from .voice import Voice
from .window_effects import set_windows_click_through


DIALOG_STYLE = """
QDialog { background: #071823; color: #c9eff5; font-family: 'Segoe UI'; }
QLineEdit, QTextBrowser, QComboBox, QDoubleSpinBox, QKeySequenceEdit { background: #06131e; border: 1px solid #17667a; padding: 5px; color: #d8f7ff; }
QPushButton { background: #0a384a; border: 1px solid #16849b; border-radius: 5px; padding: 7px; color: #d5f8ff; }
QPushButton:hover { background: #0d647b; }
QLabel, QCheckBox { color: #c9eff5; }
QCheckBox::indicator { width: 15px; height: 15px; }
QComboBox QAbstractItemView { background: #06131e; color: #d8f7ff; selection-background-color: #0d647b; }
QScrollArea { border: none; }
QSlider::groove:horizontal { height: 4px; background: #173b47; }
QSlider::handle:horizontal { width: 14px; margin: -5px 0; border-radius: 7px; background: #28d9f2; }
"""


class Worker(QThread):
    result_ready = Signal(object)
    error_ready = Signal(str)

    def __init__(self, function: Callable[[], object]) -> None:
        super().__init__()
        self.function = function

    def run(self) -> None:
        try:
            self.result_ready.emit(self.function())
        except Exception as exc:
            self.error_ready.emit(f"{type(exc).__name__}: {exc}")


class JarvisWindow(QMainWindow):
    voice_command = Signal(str)
    voice_status = Signal(str)
    hotkey_toggle = Signal()
    hotkey_stop = Signal()
    capture_done = Signal()
    capture_started = Signal()
    computer_event = Signal(str, str)
    interaction_started = Signal(str, str)
    interaction_token = Signal(str, str)
    interaction_finished = Signal(str, object)
    interaction_error = Signal(str, str)
    scan_updated = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.service = AssistantService()
        self.active = True
        self.hud_visible = False
        self.workers: set[Worker] = set()
        self._scan_running = False
        self._continuous_scan = False
        self._restoring_layout = False
        self._animations = []
        self._animating = False
        self._external_window: int | None = None
        self.setWindowTitle("JARVIS")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool)
        self.resize(1, 1)
        self._build_panels()
        self._build_capture_indicator()
        self.overlay = DesktopOverlay()
        self.overlay.set_geometry(QApplication.primaryScreen().geometry())
        self.overlay.setWindowOpacity(0.9)
        set_windows_click_through(self.overlay, True)
        self._apply_saved_layout()
        QApplication.primaryScreen().availableGeometryChanged.connect(
            lambda geometry: self._apply_saved_layout()
        )

        self.voice = Voice(self.voice_command.emit, self.voice_status.emit)
        self.voice_command.connect(self.submit_command)
        self.voice_status.connect(self._set_voice_status)
        self.hotkey_toggle.connect(self.toggle_hud)
        self.hotkey_stop.connect(self.emergency_stop)
        self.capture_done.connect(self._restore_after_capture)
        self.capture_started.connect(self._begin_computer_capture)
        self.hotkeys = GlobalHotkeys(self.hotkey_toggle.emit, self.hotkey_stop.emit)
        self.hotkey_error = ""
        try:
            self.hotkeys.start(config.settings.hotkey_toggle, config.settings.hotkey_stop)
        except (ValueError, RuntimeError) as exc:
            self.hotkey_error = str(exc)

        self.scan_timer = QTimer(self)
        self.scan_timer.timeout.connect(self.start_scan)
        self.scan_timer.start(round(config.settings.scan_interval * 1000))
        self.status_timer = QTimer(self)
        self.status_timer.timeout.connect(self._refresh_status)
        self.status_timer.start(400)
        if config.settings.microphone_enabled:
            self._start_microphone()
        self._append("JARVIS", f"Distributed HUD online. Drag any panel by its title, resize from its corner, or press {config.settings.hotkey_toggle} to hide everything.")
        if self.hotkey_error:
            self.shortcuts.setText("GLOBAL SHORTCUTS UNAVAILABLE — OPEN SETTINGS")
            self._append(
                "JARVIS",
                "JARVIS started, but Windows could not register the global shortcuts. "
                "Another app may be using them. Open Settings to choose different shortcuts. " + self.hotkey_error,
            )

    def _build_panels(self) -> None:
        self.panels: dict[str, HudPanel] = {}
        for name, title, clear in (
            ("status", "SYSTEM STATUS // JARVIS", False),
            ("visual", "NEURAL ACTIVITY", True),
            ("process", "WORKING PROCESS", False),
            ("quick", "INTERACTIVE MODULES", False),
            ("command", "COMMAND INTERFACE", False),
        ):
            panel = HudPanel(name, title, self._panel_geometry_changed, clear=clear)
            self.panels[name] = panel

        status = self.panels["status"].content
        self.status_labels = {}
        status_grid = QGridLayout()
        status_grid.setHorizontalSpacing(12)
        status_grid.setVerticalSpacing(9)
        for row, (key, label) in enumerate((
            ("online", "System"),
            ("activity", "Current activity"),
            ("processing", "Processing"),
            ("internet", "Internet research"),
            ("screen", "Screen capture / OCR"),
            ("input", "Mouse + keyboard"),
            ("voice", "Voice"),
            ("memory", "Persistent memory"),
        )):
            name = QLabel(label.upper())
            name.setObjectName("muted")
            value = QLabel("READY")
            value.setObjectName("value")
            value.setWordWrap(True)
            value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            status_grid.addWidget(name, row, 0)
            status_grid.addWidget(value, row, 1)
            self.status_labels[key] = value
        status.addLayout(status_grid)
        status.addStretch()
        auto_row = QHBoxLayout()
        self.auto_scan = QCheckBox("CONTINUOUS OCR")
        auto_row.addWidget(self.auto_scan)
        status.addLayout(auto_row)
        self.shortcuts = QLabel(f"{config.settings.hotkey_toggle}  Show / hide HUD\n{config.settings.hotkey_stop}  Emergency stop")
        self.shortcuts.setObjectName("muted")
        status.addWidget(self.shortcuts)

        visual = self.panels["visual"].content
        self.visualizer = Visualizer()
        visual.addWidget(self.visualizer, 1)
        self.mode_label = QLabel("READY FOR YOUR COMMAND")
        self.mode_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.mode_label.setObjectName("panelTitle")
        visual.addWidget(self.mode_label)
        self.waveform = Waveform()
        visual.addWidget(self.waveform)
        self.voice_indicator = QLabel("Voice output ready; microphone off by default")
        self.voice_indicator.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.voice_indicator.setObjectName("muted")
        visual.addWidget(self.voice_indicator)

        process = self.panels["process"].content
        self.website = self._process_label(process, "ACTIVE WINDOW / URL", "Not scanned")
        self.question = self._process_label(process, "CURRENT QUESTION", "Not scanned")
        self.options = self._process_label(process, "DETECTED OPTIONS", "None")
        self.selected = self._process_label(process, "ANSWER / SUBMISSION", "Controlled by you")
        self.confidence = self._process_label(process, "OCR CONFIDENCE", "Not available")
        sources_title = QLabel("RESEARCH SOURCES")
        sources_title.setObjectName("muted")
        process.addWidget(sources_title)
        self.sources = QTextBrowser()
        self.sources.setOpenExternalLinks(True)
        self.sources.setMaximumHeight(80)
        process.addWidget(self.sources)
        conversation_title = QLabel("REASONING / CONVERSATION")
        conversation_title.setObjectName("muted")
        process.addWidget(conversation_title)
        self.conversation = QTextBrowser()
        self.conversation.setOpenExternalLinks(True)
        process.addWidget(self.conversation, 1)

        quick = self.panels["quick"].content
        grid = QGridLayout()
        actions = (
            ("SCAN", self.start_scan),
            ("RESEARCH", self.research_current),
            ("POSTER", self.poster_current),
            ("GOOGLE DOCS", self.google_doc_current),
            ("SETTINGS", self.show_settings),
            ("DIAGNOSTICS", self.show_diagnostics),
            ("RESET LAYOUT", self.reset_layout),
            ("DOCUMENTS", lambda: os.startfile(str(OUTPUT_DIR))),
        )
        for index, (label, callback) in enumerate(actions):
            button = QPushButton(label)
            button.clicked.connect(callback)
            grid.addWidget(button, index // 2, index % 2)
        quick.addLayout(grid)
        quick.addStretch()

        command = self.panels["command"].content
        input_row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Ask, scan, explain, research, create a poster or Google Doc, automate an ordinary app…")
        self.input.returnPressed.connect(self.submit_command)
        input_row.addWidget(self.input, 1)
        send = QPushButton("SEND")
        send.clicked.connect(self.submit_command)
        input_row.addWidget(send)
        command.addLayout(input_row)
        buttons = QHBoxLayout()
        self.activate_button = QPushButton("DEACTIVATE")
        self.activate_button.clicked.connect(self.toggle_active)
        self.scan_button = QPushButton("SCAN")
        self.scan_button.clicked.connect(self.start_scan)
        self.voice_button = QPushButton("VOICE: OFF")
        self.voice_button.clicked.connect(self.toggle_microphone)
        pause = QPushButton("PAUSE")
        pause.clicked.connect(self.pause)
        stop = QPushButton("EMERGENCY STOP")
        stop.setObjectName("stop")
        stop.clicked.connect(self.emergency_stop)
        hide = QPushButton("HIDE")
        hide.clicked.connect(self.toggle_hud)
        passthrough = QPushButton("PASS-THROUGH")
        passthrough.clicked.connect(self.enable_passthrough)
        for button in (self.activate_button, self.scan_button, self.voice_button, pause, stop, hide, passthrough):
            buttons.addWidget(button)
        command.addLayout(buttons)

    def _build_capture_indicator(self) -> None:
        self.capture_indicator = QWidget(
            None,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool,
        )
        self.capture_indicator.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.capture_indicator.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        layout = QVBoxLayout(self.capture_indicator)
        layout.setContentsMargins(0, 0, 0, 0)
        label = QLabel("SCREEN / INPUT ACTIVITY ACTIVE")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet(
            "background: rgba(90,8,22,240); color: #ffe8ed; border: 1px solid #ff5d72;"
            "border-radius: 7px; padding: 9px; font-family: Consolas; font-weight: bold;"
        )
        layout.addWidget(label)
        screen = QApplication.primaryScreen().availableGeometry()
        self.capture_indicator.setGeometry(screen.right() - 300, screen.top() + 12, 285, 40)
        self.capture_indicator.hide()

    def _process_label(self, layout: QVBoxLayout, name: str, value: str) -> QLabel:
        title = QLabel(name)
        title.setObjectName("muted")
        layout.addWidget(title)
        label = QLabel(value)
        label.setObjectName("value")
        label.setWordWrap(True)
        label.setMaximumHeight(55)
        layout.addWidget(label)
        return label

    def _default_geometries(self) -> dict[str, list[int]]:
        screen = QApplication.primaryScreen().availableGeometry()
        x, y, width, height = screen.x(), screen.y(), screen.width(), screen.height()
        scale = config.settings.hud_scale
        status_width = round(330 * scale)
        process_width = round(480 * scale)
        visual_width = round(min(560 * scale, height - 370))
        command_width = round(min(1200 * scale, width - 650))
        command_height = round(155 * scale)
        return {
            "status": [x + 22, y + 90, status_width, round(min(440 * scale, height * 0.38))],
            "quick": [x + 22, y + height - 365, status_width, 175],
            "visual": [x + (width - visual_width) // 2, y + (height - visual_width) // 2 - 15, visual_width, visual_width],
            "process": [x + width - process_width - 22, y + 90, process_width, round(min(700 * scale, height - 360))],
            "command": [x + (width - command_width) // 2, y + height - command_height - 24, command_width, command_height],
        }

    def _apply_saved_layout(self) -> None:
        self._restoring_layout = True
        defaults = self._default_geometries()
        screen = QApplication.primaryScreen().availableGeometry()
        for name, panel in self.panels.items():
            values = config.settings.panel_geometries.get(name, defaults[name])
            if len(values) != 4:
                values = defaults[name]
            x, y, width, height = [int(value) for value in values]
            width = max(230, min(width, screen.width() - 30))
            height = max(130, min(height, screen.height() - 30))
            x = max(screen.left(), min(x, screen.right() - width + 1))
            y = max(screen.top(), min(y, screen.bottom() - height + 1))
            panel.setGeometry(x, y, width, height)
            panel.setWindowOpacity(config.settings.opacity)
        self._restoring_layout = False

    def _panel_geometry_changed(self, name: str, geometry: list[int]) -> None:
        if self._restoring_layout or self._animating:
            return
        positions = dict(config.settings.panel_geometries)
        positions[name] = geometry
        config.save(panel_geometries=positions)

    def reset_layout(self) -> None:
        config.save(panel_geometries={})
        self._apply_saved_layout()
        self._append("JARVIS", "HUD panels returned to their default positions.")

    def show(self) -> None:
        if hasattr(self, "panels"):
            self.set_hud_visible(True, animate=True)
        else:
            super().show()

    def hide(self) -> None:
        if hasattr(self, "panels"):
            self.set_hud_visible(False)
        else:
            super().hide()

    def set_hud_visible(self, visible: bool, animate: bool = False) -> None:
        self.hud_visible = visible
        for panel in self.panels.values():
            panel.setVisible(visible)
            if visible:
                set_windows_click_through(panel, False)
        self.overlay.setVisible(visible and config.settings.overlay_enabled)
        if visible:
            set_windows_click_through(self.overlay, True)
            for panel in self.panels.values():
                panel.raise_()
            if animate:
                self._animate_startup()

    def _animate_startup(self) -> None:
        if not config.settings.animations_enabled:
            for panel in self.panels.values():
                panel.setWindowOpacity(config.settings.opacity)
            self.overlay.setWindowOpacity(0.9)
            self._startup_finished()
            return
        self._animating = True
        for animation in self._animations:
            animation.stop()
        self._animations = []
        self.visualizer.set_mode("BOOTING")
        self.mode_label.setText("INITIALIZING JARVIS…")
        screen = QApplication.primaryScreen().availableGeometry()
        for index, panel in enumerate(self.panels.values()):
            final = panel.geometry()
            width, height = final.width(), final.height()
            start = QRect(
                screen.center().x() - width // 4,
                screen.center().y() - height // 4,
                max(1, width // 2),
                max(1, height // 2),
            )
            panel.setGeometry(start)
            opacity = QPropertyAnimation(panel, b"windowOpacity", self)
            opacity.setDuration(520 + index * 90)
            opacity.setStartValue(0.0)
            opacity.setEndValue(config.settings.opacity)
            opacity.setEasingCurve(QEasingCurve.Type.OutCubic)
            geometry = QPropertyAnimation(panel, b"geometry", self)
            geometry.setDuration(650 + index * 90)
            geometry.setStartValue(start)
            geometry.setEndValue(final)
            geometry.setEasingCurve(QEasingCurve.Type.OutBack)
            self._animations.extend((opacity, geometry))
            opacity.start()
            geometry.start()
        overlay_animation = QPropertyAnimation(self.overlay, b"windowOpacity", self)
        overlay_animation.setDuration(800)
        overlay_animation.setStartValue(0.0)
        overlay_animation.setEndValue(0.9)
        self._animations.append(overlay_animation)
        overlay_animation.start()
        QTimer.singleShot(1250, self._startup_finished)

    def _startup_finished(self) -> None:
        self._animating = False
        if self.active and not self.service.paused:
            self.visualizer.set_mode("ONLINE")
            self.mode_label.setText("JARVIS ONLINE // ALL SYSTEMS READY")

    def _animate_shutdown(self) -> None:
        self._shutdown_geometries = {name: panel.geometry() for name, panel in self.panels.items()}
        if not config.settings.animations_enabled:
            self._shutdown_finished()
            return
        self._animating = True
        self.hud_visible = True
        self.visualizer.set_mode("STOPPED")
        self.overlay.set_mode("STOPPED")
        self.mode_label.setText("SHUTTING DOWN JARVIS…")
        for panel in self.panels.values():
            final = panel.geometry()
            centre = final.center()
            end = QRect(centre.x() - final.width() // 5, centre.y() - final.height() // 5, max(1, final.width() * 2 // 5), max(1, final.height() * 2 // 5))
            opacity = QPropertyAnimation(panel, b"windowOpacity", self)
            opacity.setDuration(430)
            opacity.setStartValue(panel.windowOpacity())
            opacity.setEndValue(0.0)
            geometry = QPropertyAnimation(panel, b"geometry", self)
            geometry.setDuration(430)
            geometry.setStartValue(final)
            geometry.setEndValue(end)
            self._animations.extend((opacity, geometry))
            opacity.start()
            geometry.start()
        QTimer.singleShot(480, self._shutdown_finished)

    def _shutdown_finished(self) -> None:
        for name, panel in self.panels.items():
            panel.hide()
            panel.setGeometry(self._shutdown_geometries[name])
            panel.setWindowOpacity(config.settings.opacity)
        self._animating = False
        self.overlay.hide()
        self.overlay.setWindowOpacity(0.9)
        self.hud_visible = False

    def activate(self) -> None:
        self.active = True
        self.service.paused = False
        self.service.automation.reset()
        self.activate_button.setText("DEACTIVATE")
        self.visualizer.set_mode("ONLINE")
        self.waveform.mode = "ONLINE"
        self.overlay.set_mode("ONLINE")
        self.set_hud_visible(True, animate=True)

    def toggle_hud(self) -> None:
        self.set_hud_visible(not self.hud_visible, animate=not self.hud_visible)

    def run_task(
        self,
        label: str,
        function: Callable[[], object],
        callback: Callable[[object], None],
        channel: str = "assistant",
    ) -> Worker:
        self.mode_label.setText(label.upper())
        self.visualizer.set_mode("THINKING" if "scan" not in label.lower() else "SCANNING")
        self.status_labels["processing"].setText("WORKING")
        worker = Worker(function)
        worker.channel = channel
        self.workers.add(worker)
        worker.result_ready.connect(callback)
        worker.error_ready.connect(lambda message: self._worker_error(channel, message))
        worker.finished.connect(lambda: self._worker_finished(worker))
        worker.start()
        return worker

    def _worker_finished(self, worker: Worker) -> None:
        self.workers.discard(worker)
        self._scan_running = False
        self.status_labels["processing"].setText("IDLE")
        if self.active and not self.service.paused:
            self.visualizer.set_mode("ONLINE")
            self.mode_label.setText("READY FOR YOUR COMMAND")

    def _worker_error(self, channel: str, message: str) -> None:
        self._task_error(message)
        if channel == "computer":
            self.computer_event.emit("error", message)
        self.interaction_error.emit(channel, message)

    def _task_error(self, message: str) -> None:
        self.capture_indicator.hide()
        self._restore_after_capture()
        self._append("JARVIS", "I couldn’t complete that action. " + message)
        self.mode_label.setText("ACTION NEEDS ATTENTION")

    def start_scan(self) -> None:
        if not self.active or self.service.paused or self._scan_running or self.service.computer_active:
            return
        if self.sender() == self.scan_timer and not self.auto_scan.isChecked():
            return
        self._scan_running = True
        self._continuous_scan = self.sender() == self.scan_timer
        self.status_labels["screen"].setText("CAPTURING — INDICATOR ON")
        self.capture_indicator.show()
        self._hide_for_capture()
        QTimer.singleShot(180, self._run_hidden_scan)

    def _begin_computer_capture(self) -> None:
        self.capture_indicator.show()
        self._hide_for_capture()

    def _hide_for_capture(self) -> None:
        for panel in self.panels.values():
            panel.hide()
        self.overlay.hide()

    def _run_hidden_scan(self) -> None:
        self.run_task(
            "Scanning screen",
            lambda: self.service.scan(after_capture=self.capture_done.emit),
            self._scan_finished,
        )

    def _scan_finished(self, result: object) -> None:
        self.capture_indicator.hide()
        self._restore_after_capture()
        self._update_scan(result)
        if not self._continuous_scan:
            self._append("JARVIS", result.brief())

    def _update_scan(self, scan: ScreenAnalysis) -> None:
        self.scan_updated.emit(scan)
        self.website.setText(scan.url or scan.website or scan.window_title or "Unknown")
        self.question.setText(scan.question or "No clear question detected")
        self.options.setText(" | ".join(scan.options) if scan.options else "No standard options detected")
        self.selected.setText("Controlled by you")
        if scan.regions:
            confidence = sum(region.confidence for region in scan.regions) / len(scan.regions)
            self.confidence.setText(f"{confidence:.0f}% average OCR confidence (not answer confidence)")
        else:
            self.confidence.setText("No readable text")
        self.status_labels["screen"].setText(f"IDLE — {len(scan.regions)} TEXT REGIONS")

    def submit_command(self, text: str | None = None) -> None:
        if not self.active:
            self._append("JARVIS", "JARVIS is deactivated. Activate it before sending commands.")
            return
        command = (text if isinstance(text, str) else self.input.text()).strip()
        if not command:
            return
        lowered = command.lower()
        if self.service.computer_active and lowered not in {
            "stop", "stop everything", "emergency stop", "pause", "pause automation", "resume", "resume automation"
        }:
            self.input.clear()
            self.voice.stop_speaking()
            self.interaction_started.emit("assistant", command)
            self._append("YOU", command)
            self.service.steer_computer(command)
            self.computer_event.emit("steering", command)
            return
        if any(worker.isRunning() for worker in self.workers) and lowered not in {
            "stop", "stop everything", "emergency stop", "pause", "pause automation"
        }:
            self._append("JARVIS", "A task is still running. Wait for it to finish or use Emergency Stop.")
            return
        computer_match = re.match(
            r"^(?:hey,?\s+jarvis[, ]*)?\s*(?:computer use|live computer use|use (?:my )?computer|control (?:my )?computer)(?:\s+to|\s+and)?[\s,:—–-]+(.+)",
            command,
            re.IGNORECASE | re.DOTALL,
        )
        if computer_match:
            self.input.clear()
            self.submit_computer_task(computer_match.group(1))
            return
        self.input.clear()
        self.voice.stop_speaking()
        self.interaction_started.emit("assistant", command)
        self._append("YOU", command)
        input_action = re.match(r"^(?:type|press|hotkey|scroll)\b", lowered)
        if input_action:
            self.capture_indicator.show()
            if not self._focus_previous_application():
                self.capture_indicator.hide()
                return
        hide_for_screen = any(term in lowered for term in ("scan", "what website", "click "))
        hide_for_screen = hide_for_screen or (
            self.service.last_scan is None and self.service._needs_screen(command)
        )
        if hide_for_screen:
            self.capture_indicator.show()
            self._hide_for_capture()

        def execute() -> dict:
            try:
                if input_action:
                    time.sleep(0.15)
                return self.service.command(
                    command,
                    after_capture=self.capture_done.emit,
                    on_token=lambda token: self.interaction_token.emit("assistant", token),
                )
            finally:
                if hide_for_screen:
                    self.capture_done.emit()

        self.run_task("Processing command", execute, self._command_finished)

    def submit_computer_task(self, task: str) -> None:
        task = task.strip()
        if not task:
            self.computer_event.emit("error", "Describe the desktop task first.")
            return
        if self.service.computer_active:
            self.service.steer_computer(task)
            self.computer_event.emit("steering", task)
            return
        if not self.active or self.service.paused:
            self.computer_event.emit("error", "Reactivate or resume JARVIS before starting computer use.")
            return
        if any(worker.isRunning() for worker in self.workers):
            self.computer_event.emit("error", "Another task is still running. Wait for it to finish or use Emergency Stop.")
            return
        if not self._focus_previous_application():
            self.computer_event.emit("error", "Open the destination app first, then return to JARVIS and start the task.")
            return
        self.voice.stop_speaking()
        self.computer_event.emit("task", task)
        self.run_task(
            "Live computer use",
            lambda: self.service.computer_use(
                task,
                on_status=lambda message: self.computer_event.emit("status", message),
                on_scan=self.scan_updated.emit,
                on_approval=lambda reason: self.computer_event.emit("approval", reason),
                before_capture=self.capture_started.emit,
            ),
            self._computer_finished,
            channel="computer",
        )

    def _computer_finished(self, result: object) -> None:
        self.capture_indicator.hide()
        self._restore_after_capture()
        answer = result.get("answer", "Computer use finished.")
        self.computer_event.emit("finished", answer)
        self.voice.speak(answer[:600])

    def submit_tutor(self, message: str, mode: str) -> None:
        message = message.strip()
        if not message:
            return
        if not self.active or self.service.paused:
            self.interaction_error.emit("tutor", "Reactivate or resume JARVIS before starting a tutor session.")
            return
        if any(worker.isRunning() for worker in self.workers):
            self.interaction_error.emit("tutor", "Another task is still running. Wait for it to finish or use Emergency Stop.")
            return
        self.voice.stop_speaking()
        self.interaction_started.emit("tutor", message)
        self.run_task(
            "Tutoring",
            lambda: self.service.tutor(
                message,
                mode,
                on_token=lambda token: self.interaction_token.emit("tutor", token),
            ),
            self._tutor_finished,
            channel="tutor",
        )

    def _tutor_finished(self, result: object) -> None:
        answer = result.get("answer", "No response.")
        self.interaction_finished.emit("tutor", result)
        self.voice.speak(re.sub(r"https?://\S+", "link provided", answer)[:1200])

    def _command_finished(self, result: object) -> None:
        self.interaction_finished.emit("assistant", result)
        self.capture_indicator.hide()
        self._restore_after_capture()
        answer = result.get("answer", "No response.")
        self._append("JARVIS", answer)
        if isinstance(result.get("scan"), ScreenAnalysis):
            self._update_scan(result["scan"])
        if "sources" in result:
            self._update_sources(result["sources"])
        spoken = re.sub(r"https?://\S+", "link provided", answer)
        self.voice.speak(spoken[:1200])

    def research_current(self) -> None:
        query = self.input.text().strip() or (self.service.last_scan.question if self.service.last_scan else "")
        if query:
            self.submit_command("research " + query)
        else:
            self._append("JARVIS", "Type a research topic or scan a question first.")

    def poster_current(self) -> None:
        topic = self.input.text().strip() or (self.service.last_scan.question if self.service.last_scan else "")
        if topic:
            self.submit_command("make a poster about " + topic)
        else:
            self._append("JARVIS", "Type a poster topic first.")

    def google_doc_current(self) -> None:
        topic = self.input.text().strip() or (self.service.last_scan.question if self.service.last_scan else "")
        if topic:
            self.submit_command("create a google doc about " + topic)
        else:
            self._append("JARVIS", "Type a Google Doc topic first.")

    def _update_sources(self, sources: list[ResearchResult]) -> None:
        blocks = []
        for source in sources:
            title = html.escape(source.title)
            url = html.escape(source.url, quote=True)
            error = "<br>Page read error: " + html.escape(source.error) if source.error else ""
            blocks.append(f"<a href='{url}' style='color:#57e8fa'>{title}</a>{error}")
        self.sources.setHtml("<br><br>".join(blocks))

    def _append(self, speaker: str, text: str) -> None:
        escaped = html.escape(text).replace("\n", "<br>")
        escaped = re.sub(
            r"(https?://[^\s<]+)",
            r"<a href='\1' style='color:#57e8fa'>\1</a>",
            escaped,
        )
        self.conversation.append(f"<span style='color:{config.settings.accent_colour}'><b>{speaker}</b></span><br>{escaped}<br>")
        self.conversation.verticalScrollBar().setValue(self.conversation.verticalScrollBar().maximum())

    def toggle_active(self) -> None:
        if self.active:
            self.active = False
            self.service.stop()
            self.capture_indicator.hide()
            self.voice.stop_listening()
            self.voice.stop_speaking()
            self.auto_scan.setChecked(False)
            self.activate_button.setText("ACTIVATE")
            self.visualizer.set_mode("OFFLINE")
            self.overlay.set_mode("STOPPED")
            self._animate_shutdown()
        else:
            self.activate()

    def pause(self) -> None:
        self.service.paused = True
        if self.service.computer_session:
            self.service.computer_session.cancel("Computer use paused by the user.")
        self.service.automation.stop()
        self.voice.stop_speaking()
        self.visualizer.set_mode("STOPPED")
        self.waveform.mode = "STOPPED"
        self.overlay.set_mode("STOPPED")
        self.mode_label.setText("PAUSED — SAY RESUME OR REACTIVATE")
        self._append("JARVIS", "Paused. Automated input and continuous scanning are stopped.")

    def emergency_stop(self) -> None:
        self.service.stop()
        self.voice.stop_speaking()
        self.service.paused = True
        self.auto_scan.setChecked(False)
        self.visualizer.set_mode("STOPPED")
        self.waveform.mode = "STOPPED"
        self.overlay.set_mode("STOPPED")
        self.status_labels["input"].setText("STOPPED BY USER")
        self.mode_label.setText("EMERGENCY STOP ACTIVE")
        self.set_hud_visible(True)
        self._append("JARVIS", "Emergency stop: all automated mouse and keyboard input has been terminated.")

    def toggle_microphone(self) -> None:
        if self.voice._listening:
            self.voice.stop_listening()
            self.voice_button.setText("VOICE: OFF")
            self.voice_indicator.setText("Microphone off")
            self.visualizer.set_mode("ONLINE")
        else:
            self._start_microphone()

    def _start_microphone(self) -> None:
        success, message = self.voice.start_listening()
        self.voice_indicator.setText(message)
        self.voice_button.setText("VOICE: ON" if success else "VOICE: OFF")
        if success:
            self.visualizer.set_mode("LISTENING")

    def _set_voice_status(self, message: str) -> None:
        self.voice_indicator.setText(message)
        self.status_labels["voice"].setText(message[:80])

    def enable_passthrough(self) -> None:
        for panel in self.panels.values():
            set_windows_click_through(panel, True)
        self.voice_indicator.setText("Panels are click-through. Press Ctrl+End to restore controls.")

    def show_settings(self) -> None:
        old_scale = config.settings.hud_scale
        old_hotkeys = config.settings.hotkey_toggle, config.settings.hotkey_stop
        self.hotkeys.stop()
        dialog = SettingsDialog(config, self.service.brain, self, voice=self.voice)
        dialog.setStyleSheet(DIALOG_STYLE)
        dialog.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        try:
            dialog.exec()
        finally:
            try:
                self.hotkeys.start(config.settings.hotkey_toggle, config.settings.hotkey_stop)
                self.hotkey_error = ""
            except (ValueError, RuntimeError) as exc:
                config.save(hotkey_toggle=old_hotkeys[0], hotkey_stop=old_hotkeys[1])
                try:
                    self.hotkeys.start(*old_hotkeys)
                    self.hotkey_error = ""
                    self._append("JARVIS", f"Shortcut change was not applied: {exc}. The previous shortcuts are active.")
                except (ValueError, RuntimeError) as fallback_exc:
                    self.hotkey_error = str(fallback_exc)
                    self._append(
                        "JARVIS",
                        "The global shortcuts are unavailable, but JARVIS is still running. "
                        "Choose different shortcuts in Settings. " + str(fallback_exc),
                    )
        for panel in self.panels.values():
            panel.setWindowOpacity(config.settings.opacity)
            panel.apply_theme()
        self.visualizer.update()
        self.waveform.update()
        self.overlay.update()
        self.shortcuts.setText(
            "GLOBAL SHORTCUTS UNAVAILABLE — OPEN SETTINGS"
            if self.hotkey_error
            else f"{config.settings.hotkey_toggle}  Show / hide HUD\n{config.settings.hotkey_stop}  Emergency stop"
        )
        self.scan_timer.setInterval(round(config.settings.scan_interval * 1000))
        self.overlay.setVisible(self.hud_visible and config.settings.overlay_enabled)
        if old_scale != config.settings.hud_scale:
            config.save(panel_geometries={})
            self._apply_saved_layout()
        if config.settings.microphone_enabled and not self.voice._listening:
            self._start_microphone()
        elif not config.settings.microphone_enabled:
            self.voice.stop_listening()
            self.voice_button.setText("VOICE: OFF")

    def show_diagnostics(self) -> None:
        dialog = DiagnosticsDialog(self.service, self)
        dialog.setStyleSheet(DIALOG_STYLE)
        dialog.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.show()

    def _remember_external_window(self) -> None:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        handle = user32.GetForegroundWindow()
        if not handle:
            return
        length = user32.GetWindowTextLengthW(handle)
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(handle, buffer, len(buffer))
        if not buffer.value.upper().startswith("JARVIS"):
            self._external_window = handle

    def _focus_previous_application(self) -> bool:
        handle = self._external_window
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        if not handle or not user32.IsWindow(handle):
            self._append("JARVIS", "Click the destination app and text field first, then run the typing command again.")
            return False
        if user32.IsIconic(handle):
            user32.ShowWindow(handle, 9)
        user32.SetForegroundWindow(handle)
        deadline = time.monotonic() + 1.0
        while time.monotonic() < deadline:
            if user32.GetForegroundWindow() == handle:
                return True
            time.sleep(0.05)
        self._append("JARVIS", "Windows did not switch to the destination app. Click its text field and try again.")
        return False

    def _refresh_status(self) -> None:
        self._remember_external_window()
        self.status_labels["online"].setText(
            "JARVIS ONLINE" if self.active and not self.service.paused else "JARVIS PAUSED" if self.active else "JARVIS OFFLINE"
        )
        self.status_labels["activity"].setText(self.service.activity.upper())
        self.status_labels["internet"].setText(
            "SEARCHING / READING" if "search" in self.service.activity.lower() else "READY"
        )
        self.status_labels["input"].setText(
            "ACTIVE — INDICATOR ON" if self.service.automation.active else "IDLE / STOP READY"
        )
        self.status_labels["memory"].setText(f"{len(self.service.memory.data['messages'])} MESSAGES SAVED")

    def _restore_after_capture(self) -> None:
        if self.hud_visible:
            for panel in self.panels.values():
                set_windows_click_through(panel, False)
                panel.show()
                panel.raise_()
            self.overlay.setVisible(config.settings.overlay_enabled)

    def closeEvent(self, event: QCloseEvent) -> None:
        self.hotkeys.stop()
        self.capture_indicator.hide()
        self.overlay.close()
        self.voice.shutdown()
        self.service.close()
        event.accept()
        QApplication.quit()
