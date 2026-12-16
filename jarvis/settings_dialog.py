from __future__ import annotations

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QColor, QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSlider,
    QVBoxLayout,
)

from .brain import Brain
from .config import ConfigManager
from .hotkeys import parse_hotkey


class ConnectionWorker(QThread):
    finished_with_result = Signal(bool, str)

    def __init__(self, brain: Brain) -> None:
        super().__init__()
        self.brain = brain

    def run(self) -> None:
        try:
            success, message = self.brain.test_connection()
            self.finished_with_result.emit(success, message)
        except Exception as exc:
            self.finished_with_result.emit(False, str(exc))


class SettingsDialog(QDialog):
    def __init__(self, config: ConfigManager, brain: Brain, parent=None) -> None:
        super().__init__(parent)
        self.config = config
        self.brain = brain
        self.worker = None
        self.setWindowTitle("JARVIS Settings")
        self.setMinimumWidth(600)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        layout.addLayout(form)
        settings = config.settings

        self.provider = QComboBox()
        self.provider.setEditable(True)
        self.provider.addItems(["ollama", "openai-compatible"])
        self.provider.setCurrentText(settings.ai_provider)
        self.base_url = QLineEdit(settings.ai_base_url)
        self.model = QLineEdit(settings.ai_model)
        self.api_key = QLineEdit()
        self.api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key.setPlaceholderText("Stored in Windows Credential Manager; leave blank to keep existing")
        self.tesseract = QLineEdit(settings.tesseract_path)
        browse = QPushButton("Browse")
        browse.clicked.connect(self._browse_tesseract)
        tesseract_row = QHBoxLayout()
        tesseract_row.addWidget(self.tesseract)
        tesseract_row.addWidget(browse)

        self.interval = QDoubleSpinBox()
        self.interval.setRange(1.0, 30.0)
        self.interval.setSuffix(" seconds")
        self.interval.setValue(settings.scan_interval)
        self.opacity = QSlider(Qt.Orientation.Horizontal)
        self.opacity.setRange(35, 100)
        self.opacity.setValue(round(settings.opacity * 100))
        self.scale = QSlider(Qt.Orientation.Horizontal)
        self.scale.setRange(80, 135)
        self.scale.setValue(round(settings.hud_scale * 100))

        self.colour = settings.accent_colour
        self.colour_button = QPushButton()
        self.colour_button.clicked.connect(self.choose_colour)
        self._update_colour_button()
        self.toggle_hotkey = QKeySequenceEdit(QKeySequence(settings.hotkey_toggle))
        self.stop_hotkey = QKeySequenceEdit(QKeySequence(settings.hotkey_stop))
        self.toggle_hotkey.setToolTip("Click this field, then press the desired global shortcut")
        self.stop_hotkey.setToolTip("Click this field, then press the desired global shortcut")

        self.voice = QCheckBox("Speak answers with Windows voices")
        self.voice.setChecked(settings.voice_enabled)
        self.microphone = QCheckBox("Listen for voice commands at startup")
        self.microphone.setChecked(settings.microphone_enabled)
        self.captures = QCheckBox("Save latest screen capture for troubleshooting")
        self.captures.setChecked(settings.save_captures)
        self.overlay = QCheckBox("Show interactive desktop overlay")
        self.overlay.setChecked(settings.overlay_enabled)
        self.animations = QCheckBox("Enable HUD motion, scanning lines and transitions")
        self.animations.setChecked(settings.animations_enabled)
        self.approval = QCheckBox("Require approval for automation action sequences")
        self.approval.setChecked(settings.automation_approval)

        form.addRow("AI provider", self.provider)
        form.addRow("AI base URL", self.base_url)
        form.addRow("AI model", self.model)
        form.addRow("API key", self.api_key)
        form.addRow("Tesseract path", tesseract_row)
        form.addRow("Continuous scan interval", self.interval)
        form.addRow("HUD opacity", self.opacity)
        form.addRow("HUD size", self.scale)
        form.addRow("Accent colour", self.colour_button)
        form.addRow("Show / hide hotkey", self.toggle_hotkey)
        form.addRow("Emergency Stop hotkey", self.stop_hotkey)
        form.addRow(self.voice)
        form.addRow(self.microphone)
        form.addRow(self.captures)
        form.addRow(self.overlay)
        form.addRow(self.animations)
        form.addRow(self.approval)

        self.test_result = QLabel("For shortcuts, click a field and press the keys. Ollama: start Ollama and pull the configured model. Custom API: use its /v1 base URL.")
        self.test_result.setWordWrap(True)
        layout.addWidget(self.test_result)
        self.test_button = QPushButton("Test AI connection")
        self.test_button.clicked.connect(self.test_connection)
        layout.addWidget(self.test_button)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _browse_tesseract(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Locate tesseract.exe", self.tesseract.text(), "Executable (*.exe)")
        if path:
            self.tesseract.setText(path)

    def choose_colour(self) -> None:
        colour = QColorDialog.getColor(QColor(self.colour), self, "Choose the JARVIS accent colour")
        if colour.isValid():
            self.colour = colour.name()
            self._update_colour_button()

    def _update_colour_button(self) -> None:
        colour = QColor(self.colour)
        luminance = colour.red() * 0.299 + colour.green() * 0.587 + colour.blue() * 0.114
        text_colour = "#031018" if luminance > 150 else "#effdff"
        self.colour_button.setText(f"Choose colour  •  {self.colour.upper()}")
        self.colour_button.setStyleSheet(
            f"background: {self.colour}; color: {text_colour}; border: 1px solid {self.colour}; padding: 8px;"
        )

    def save(self) -> None:
        toggle = self.toggle_hotkey.keySequence().toString()
        stop = self.stop_hotkey.keySequence().toString()
        if parse_hotkey(toggle) == parse_hotkey(stop):
            raise ValueError("The HUD and Emergency Stop shortcuts must be different.")
        self.config.save(
            ai_provider=self.provider.currentText().strip(),
            ai_base_url=self.base_url.text().strip(),
            ai_model=self.model.text().strip(),
            tesseract_path=self.tesseract.text().strip(),
            scan_interval=self.interval.value(),
            opacity=self.opacity.value() / 100,
            hud_scale=self.scale.value() / 100,
            accent_colour=self.colour,
            hotkey_toggle=toggle,
            hotkey_stop=stop,
            voice_enabled=self.voice.isChecked(),
            microphone_enabled=self.microphone.isChecked(),
            save_captures=self.captures.isChecked(),
            overlay_enabled=self.overlay.isChecked(),
            animations_enabled=self.animations.isChecked(),
            automation_approval=self.approval.isChecked(),
        )
        if self.api_key.text().strip():
            self.config.set_api_key(self.api_key.text().strip())

    def test_connection(self) -> None:
        try:
            self.save()
        except ValueError as exc:
            self.test_result.setText(str(exc))
            return
        self.test_button.setEnabled(False)
        self.test_result.setText("Contacting the configured AI provider…")
        self.worker = ConnectionWorker(self.brain)
        self.worker.finished_with_result.connect(self._test_finished)
        self.worker.start()

    def _test_finished(self, success: bool, message: str) -> None:
        self.test_button.setEnabled(True)
        self.test_result.setText(("Connection passed: " if success else "Connection failed: ") + message)

    def accept(self) -> None:
        try:
            self.save()
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid customization", str(exc))
            return
        super().accept()
