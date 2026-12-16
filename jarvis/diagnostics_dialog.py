from __future__ import annotations

from pathlib import Path

import pyautogui
import pytesseract
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
)

from .config import find_tesseract
from .documents import create_document
from .service import AssistantService


class DiagnosticWorker(QThread):
    completed = Signal(str)
    capture_done = Signal()

    def __init__(self, service: AssistantService) -> None:
        super().__init__()
        self.service = service

    def run(self) -> None:
        rows = []

        def report(name: str, status: str, detail: str) -> None:
            rows.append(f"<tr><td><b>{name}</b></td><td>{status}</td><td>{detail}</td></tr>")

        try:
            path = find_tesseract()
            version = pytesseract.get_tesseract_version()
            report("OCR engine", "PASS", f"Tesseract {version} at {path}")
        except Exception as exc:
            report("OCR engine", "FAIL", str(exc))
        try:
            scan = self.service.scan(after_capture=self.capture_done.emit)
            report("Screen capture", "PASS", f"{len(scan.regions)} positioned text regions; {len(scan.all_text)} characters")
            report("Website recognition", "PASS" if scan.website else "LIMITED", scan.website or scan.window_title or "No browser URL detected; page title may still be available")
            report("Question recognition", "DETECTED" if scan.question else "NOT PRESENT", scan.question or "No clear question on this screen. This is not a claim of universal recognition.")
            report("Answer-field recognition", "DETECTED" if scan.options else "NOT PRESENT", " | ".join(scan.options) or "No standard lettered options detected on this screen")
        except Exception as exc:
            report("Screen capture", "FAIL", str(exc))
        try:
            sources = self.service.researcher.research("OpenStax education", 1)
            source = sources[0]
            report("Internet research", "PASS" if source.content else "LIMITED", f"{source.title} — {source.url} {source.error}")
        except Exception as exc:
            report("Internet research", "FAIL", str(exc))
        success, message = self.service.brain.test_connection()
        report("AI provider", "PASS" if success else "NOT CONFIGURED", message)
        try:
            files = create_document("JARVIS diagnostic", "## Diagnostic\n- Document generation succeeded", True)
            sizes = {kind: Path(path).stat().st_size for kind, path in files.items() if kind in {"docx", "pdf"}}
            report("Document generation", "PASS", f"Valid files created: {sizes} bytes")
            Path(files["docx"]).unlink()
            Path(files["pdf"]).unlink()
            Path(files["folder"]).rmdir()
        except Exception as exc:
            report("Document generation", "FAIL", str(exc))
        report("Mouse control", "MANUAL TEST", "Use the safe pointer test below; no movement is done without clicking it")
        report("Keyboard control", "MANUAL TEST", "Use the keyboard field below; text is typed only into that field")
        report("Question navigation", "USER CONTROLLED", "JARVIS does not automatically complete or submit assessed homework")
        report("Question formats", "HEURISTIC", "OCR supports printed text, lettered options and true/false. Diagrams, audio, video, matching and drag/drop require user interpretation and are not guaranteed")
        html = (
            "<h3>Universal compatibility report</h3>"
            "<p>This is a real check of the current screen and services. It is not a claim that every website or question type works.</p>"
            "<table border='1' cellspacing='0' cellpadding='6'>" + "".join(rows) + "</table>"
        )
        self.completed.emit(html)


class DiagnosticsDialog(QDialog):
    def __init__(self, service: AssistantService, parent=None) -> None:
        super().__init__(parent)
        self.service = service
        self.worker = None
        self.setWindowTitle("JARVIS Compatibility Diagnostics")
        self.resize(850, 650)
        layout = QVBoxLayout(self)
        self.output = QTextBrowser()
        self.output.setOpenExternalLinks(True)
        layout.addWidget(self.output)
        self.run_button = QPushButton("Run live checks")
        self.run_button.clicked.connect(self.run_checks)
        layout.addWidget(self.run_button)
        mouse_row = QHBoxLayout()
        self.mouse_button = QPushButton("Run safe mouse test")
        self.mouse_button.clicked.connect(self.mouse_test)
        self.mouse_result = QLabel("Moves the pointer 60 pixels and returns it.")
        mouse_row.addWidget(self.mouse_button)
        mouse_row.addWidget(self.mouse_result)
        layout.addLayout(mouse_row)
        layout.addWidget(QLabel("Click the button, then JARVIS will type into this field using Windows input:"))
        self.keyboard_input = QLineEdit()
        layout.addWidget(self.keyboard_input)
        self.keyboard_button = QPushButton("Run keyboard test in this field")
        self.keyboard_button.clicked.connect(self.keyboard_test)
        layout.addWidget(self.keyboard_button)
        self.keyboard_result = QLabel()
        layout.addWidget(self.keyboard_result)

    def run_checks(self) -> None:
        self.run_button.setEnabled(False)
        self.output.setHtml("<p>Running real OCR, research, AI and document checks…</p>")
        parent = self.parentWidget()
        if parent and hasattr(parent, "capture_indicator"):
            parent.capture_indicator.show()
        self.hide()
        if parent:
            parent.hide()
        self.worker = DiagnosticWorker(self.service)
        self.worker.capture_done.connect(self._restore_windows)
        self.worker.completed.connect(self._checks_finished)
        self.worker.start()

    def _checks_finished(self, html: str) -> None:
        self._restore_windows()
        parent = self.parentWidget()
        if parent and hasattr(parent, "capture_indicator"):
            parent.capture_indicator.hide()
        self.output.setHtml(html)
        self.run_button.setEnabled(True)

    def _restore_windows(self) -> None:
        parent = self.parentWidget()
        if parent:
            parent.show()
        self.show()
        self.raise_()

    def mouse_test(self) -> None:
        start = pyautogui.position()
        width, _ = pyautogui.size()
        destination = (start.x + 60 if start.x + 60 < width else start.x - 60, start.y)
        try:
            pyautogui.moveTo(*destination, duration=0.25)
            moved = pyautogui.position() == destination
            pyautogui.moveTo(*start, duration=0.25)
            returned = pyautogui.position() == start
            passed = moved and returned
            self.mouse_result.setText("PASS: pointer moved and returned." if passed else "FAIL: pointer position did not match.")
        except Exception as exc:
            self.mouse_result.setText(f"FAIL: {exc}")

    def keyboard_test(self) -> None:
        self.keyboard_input.setFocus()
        self.keyboard_input.clear()
        expected = "JARVIS keyboard test"
        try:
            pyautogui.write(expected, interval=0.025)
            actual = self.keyboard_input.text()
            self.keyboard_result.setText(
                "PASS: Windows typed the expected text." if actual == expected else f"FAIL: field contains {actual!r}."
            )
        except Exception as exc:
            self.keyboard_result.setText(f"FAIL: {exc}")
