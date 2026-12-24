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
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from .brain import Brain
from .config import ConfigManager
from .hotkeys import parse_hotkey
from .personas import PERSONAS, PERSONA_ORDER, get_persona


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
    def __init__(self, config: ConfigManager, brain: Brain, parent=None, voice=None) -> None:
        super().__init__(parent)
        self.config = config
        self.brain = brain
        self.playback = voice
        self.worker = None
        self.setWindowTitle("JARVIS Settings")
        self.setMinimumSize(720, 600)
        self.resize(780, 850)
        content = QWidget()
        layout = QVBoxLayout(content)
        form = QFormLayout()
        layout.addLayout(form)
        settings = config.settings

        self.provider = QComboBox()
        self.provider.setEditable(True)
        self.provider.addItems(["ollama", "openai-compatible"])
        self.provider.setCurrentText(settings.ai_provider)
        self.base_url = QLineEdit(settings.ai_base_url)
        self.model = QLineEdit(settings.ai_model)
        self.fast_model = QLineEdit(settings.fast_model)
        self.fast_model.setToolTip("Installed model used for ordinary chat when smart routing is enabled")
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

        self.persona = QComboBox()
        for key in PERSONA_ORDER:
            item = PERSONAS[key]
            self.persona.addItem(f"{item.name} — {item.expansion}", key)
        self.persona.setCurrentIndex(max(0, PERSONA_ORDER.index(settings.persona) if settings.persona in PERSONA_ORDER else 0))
        self.voice_engine = QComboBox()
        self.voice_engine.addItem("Neural voices (internet)", "neural")
        self.voice_engine.addItem("Offline Windows voices", "offline")
        self.voice_engine.setCurrentIndex(0 if settings.voice_engine == "neural" else 1)
        self.neural_voice = QComboBox()
        voices = sorted({item.voice for item in PERSONAS.values()})
        self.neural_voice.addItems(voices)
        self.neural_voice.setCurrentText(settings.neural_voice)
        self.persona.currentIndexChanged.connect(self._persona_changed)
        self.voice = QCheckBox("Speak answers aloud")
        self.voice.setChecked(settings.voice_enabled)
        self.microphone = QCheckBox("Listen for voice commands at startup")
        self.microphone.setChecked(settings.microphone_enabled)
        self.conversation = QCheckBox("Conversation mode: natural follow-ups without a wake phrase")
        self.conversation.setChecked(settings.conversation_mode)
        self.routing = QCheckBox("Use the fast model for ordinary chat (recommended)")
        self.routing.setChecked(settings.smart_routing)
        self.computer_speed = QComboBox()
        self.computer_speed.addItem("Deliberate — stronger model, longer pauses", "deliberate")
        self.computer_speed.addItem("Balanced — fast model, short pauses", "balanced")
        self.computer_speed.addItem("Fast — fast model, shortest pauses", "fast")
        self.computer_speed.setCurrentIndex(max(0, self.computer_speed.findData(settings.computer_speed)))
        self.mouse_override = QCheckBox("Stop live computer use when I move the mouse")
        self.mouse_override.setChecked(settings.computer_mouse_override)
        self.persona_details = QLabel()
        self.persona_details.setWordWrap(True)
        self.persona_details.setStyleSheet("font-size: 14px; color: #a9dce5; padding: 6px 0;")
        self._persona_changed()
        self.captures = QCheckBox("Save latest screen capture for troubleshooting")
        self.captures.setChecked(settings.save_captures)
        self.overlay = QCheckBox("Show interactive desktop overlay")
        self.overlay.setChecked(settings.overlay_enabled)
        self.animations = QCheckBox("Enable HUD motion, scanning lines and transitions")
        self.animations.setChecked(settings.animations_enabled)
        self.approval = QCheckBox("Require approval for sensitive computer-use actions")
        self.approval.setChecked(settings.automation_approval)

        form.addRow("AI provider", self.provider)
        form.addRow("AI base URL", self.base_url)
        form.addRow("AI model", self.model)
        form.addRow("Fast chat model", self.fast_model)
        form.addRow("API key", self.api_key)
        form.addRow("Tesseract path", tesseract_row)
        form.addRow("Continuous scan interval", self.interval)
        form.addRow("HUD opacity", self.opacity)
        form.addRow("HUD size", self.scale)
        form.addRow("Accent colour", self.colour_button)
        form.addRow("Show / hide hotkey", self.toggle_hotkey)
        form.addRow("Emergency Stop hotkey", self.stop_hotkey)
        form.addRow("AI mode / personality", self.persona)
        form.addRow("Mode description", self.persona_details)
        form.addRow("Voice engine", self.voice_engine)
        form.addRow("Neural voice", self.neural_voice)
        form.addRow(self.voice)
        form.addRow(self.microphone)
        form.addRow(self.conversation)
        form.addRow(self.routing)
        form.addRow("Computer-use speed", self.computer_speed)
        form.addRow(self.mouse_override)
        form.addRow(self.captures)
        form.addRow(self.overlay)
        form.addRow(self.animations)
        form.addRow(self.approval)

        self.test_result = QLabel("For shortcuts, click a field and press the keys. Ollama: start Ollama and pull the configured model. Custom API: use its /v1 base URL.")
        self.test_result.setWordWrap(True)
        layout.addWidget(self.test_result)
        preview_row = QHBoxLayout()
        self.test_button = QPushButton("Test AI connection")
        self.test_button.clicked.connect(self.test_connection)
        preview_row.addWidget(self.test_button)
        self.preview_button = QPushButton("Preview selected voice")
        self.preview_button.clicked.connect(self.preview_voice)
        self.preview_button.setEnabled(self.playback is not None)
        preview_row.addWidget(self.preview_button)
        layout.addLayout(preview_row)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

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
            fast_model=self.fast_model.text().strip(),
            smart_routing=self.routing.isChecked(),
            computer_speed=self.computer_speed.currentData(),
            computer_mouse_override=self.mouse_override.isChecked(),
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
            persona=self.persona.currentData(),
            voice_engine=self.voice_engine.currentData(),
            neural_voice=self.neural_voice.currentText(),
            conversation_mode=self.conversation.isChecked(),
        )
        if self.api_key.text().strip():
            self.config.set_api_key(self.api_key.text().strip())

    def _persona_changed(self) -> None:
        persona = get_persona(self.persona.currentData())
        self.neural_voice.setCurrentText(persona.voice)
        if hasattr(self, "persona_details"):
            self.persona_details.setText(persona.description)

    def preview_voice(self) -> None:
        try:
            self.save()
        except ValueError as exc:
            self.test_result.setText(str(exc))
            return
        self.test_result.setText("Generating a live voice preview…")
        self.playback.preview()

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
