from __future__ import annotations

import html
import math
import os
import random
import re
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QCloseEvent, QColor, QFont, QPainter, QPainterPath, QPen, QPixmap, QTextCursor
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from .config import OUTPUT_DIR, config
from .models import ResearchResult, ScreenAnalysis
from .personas import PERSONAS, PERSONA_ORDER, get_persona
from .visualizer import Visualizer


APP_STYLE = """
QMainWindow { background: #020d16; color: #d9f3f7; }
QWidget { font-family: 'Segoe UI'; font-size: 15px; color: #cce4e9; }
QWidget#appRoot, QWidget#scrollBody { background: transparent; }
QFrame#sidebar { background: #04121c; border-right: 1px solid #176273; }
QLabel { background: transparent; }
QLabel#brand { color: #effdff; font-size: 25px; font-weight: 700; letter-spacing: 4px; }
QLabel#eyebrow { color: #48dcea; font-family: Consolas; font-size: 11px; font-weight: 600; letter-spacing: 1px; }
QLabel#pageTitle { color: #effdff; font-family: Consolas; font-size: 25px; font-weight: 600; letter-spacing: 2px; }
QLabel#muted { color: #91b2bc; font-size: 14px; }
QLabel#cardTitle { color: #dff9fc; font-size: 14px; font-weight: 600; }
QFrame#card { background: transparent; border: none; }
QPushButton { background: #092632; color: #c9edf2; border: 1px solid #1a6474; border-radius: 2px; padding: 10px 13px; font-family: Consolas; font-size: 12px; }
QPushButton:hover { background: #0d3c49; border-color: #43e1ed; color: #f0feff; }
QPushButton:pressed { background: #061a23; }
QPushButton:disabled { color: #47646d; background: #08171e; border-color: #17343e; }
QPushButton#primary { background: #0b5261; color: #eaffff; border-color: #35c8d8; font-weight: 600; }
QPushButton#primary:hover { background: #0d7180; }
QPushButton#nav, QPushButton#sidebarAction { background: transparent; border: none; border-radius: 5px; color: #9bb0b8; text-align: left; padding: 10px 12px; font-family: 'Segoe UI'; font-size: 14px; }
QPushButton#nav:hover, QPushButton#sidebarAction:hover { background: #10252e; color: #effcff; }
QPushButton#nav:checked { background: #12303a; color: #72e6ef; }
QPushButton#recent { background: transparent; border: none; border-radius: 4px; color: #78939c; text-align: left; padding: 7px 10px; font-size: 12px; }
QPushButton#recent:hover { background: #0e232c; color: #d7f4f7; }
QLabel#section { color: #59727c; font-size: 11px; font-weight: 600; padding-top: 8px; }
QPushButton#danger { background: #3a1420; color: #ffc0c9; border-color: #8b3043; }
QPushButton#danger:hover { background: #5d1c2c; border-color: #e0526b; }
QLineEdit, QComboBox, QTextBrowser { background: #03121b; color: #d7f0f4; border: 1px solid #185365; border-radius: 2px; padding: 8px; selection-background-color: #14677a; }
QLineEdit, QComboBox { font-family: Consolas; font-size: 13px; min-height: 22px; }
QTextBrowser { font-size: 15px; }
QLineEdit:focus, QComboBox:focus { border-color: #42dce9; }
QTextBrowser { padding: 14px; }
QTextBrowser#liveResponse { background: #061e29; border-color: #2b9fb0; color: #c9f2f5; }
QComboBox::drop-down { border: none; width: 24px; }
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { background: #04121a; width: 8px; }
QScrollBar::handle:vertical { background: #1b6372; min-height: 30px; }
QToolTip { background: #08232e; color: #e7fcff; border: 1px solid #2e8b99; padding: 5px; }
"""


class TechCanvas(QWidget):
    def __init__(self) -> None:
        super().__init__()
        rng = random.Random(73)
        self.nodes = [(rng.random(), rng.random()) for _ in range(42)]

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#020e17"))
        painter.setPen(QPen(QColor(25, 112, 132, 42), 1))
        for x in range(0, self.width(), 72):
            painter.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), 72):
            painter.drawLine(0, y, self.width(), y)
        painter.setPen(QPen(QColor(52, 218, 232, 100), 1.5))
        for nx, ny in self.nodes:
            painter.drawEllipse(int(nx * self.width()), int(ny * self.height()), 2, 2)


class TechCard(QFrame):
    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(1, 1, -2, -2)
        cut = 12
        path = QPainterPath()
        path.moveTo(rect.left() + cut, rect.top())
        path.lineTo(rect.right(), rect.top())
        path.lineTo(rect.right(), rect.bottom() - cut)
        path.lineTo(rect.right() - cut, rect.bottom())
        path.lineTo(rect.left(), rect.bottom())
        path.lineTo(rect.left(), rect.top() + cut)
        path.closeSubpath()
        painter.fillPath(path, QColor(3, 20, 29, 238))
        painter.strokePath(path, QPen(QColor(25, 119, 137, 190), 1))
        painter.setPen(QPen(QColor("#39d8e6"), 2))
        painter.drawLine(rect.left() + 1, rect.top() + cut, rect.left() + 1, rect.top() + 34)
        painter.drawLine(rect.left() + cut, rect.top() + 1, rect.left() + 42, rect.top() + 1)


class NeuralProgress(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.active = False
        self.activity = "THINKING"
        self.phase = 0.0
        self.started = 0.0
        self.setFixedHeight(58)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._advance)

    def set_active(self, active: bool, activity: str = "THINKING") -> None:
        if active and not self.active:
            self.started = time.monotonic()
        self.active = active
        self.activity = activity.upper()
        self.setVisible(active)
        if active and config.settings.animations_enabled:
            self.timer.start(45)
        else:
            self.timer.stop()
        self.update()

    def _advance(self) -> None:
        self.phase += 0.065
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(1, 1, -2, -2)
        painter.fillRect(rect, QColor(3, 23, 33, 245))
        painter.setPen(QPen(QColor(24, 105, 121), 1))
        painter.drawRect(rect)
        elapsed = max(0, int(time.monotonic() - self.started)) if self.active else 0
        painter.setFont(QFont("Consolas", 10, QFont.Weight.Bold))
        painter.setPen(QColor("#54e5ef"))
        painter.drawText(12, 19, "NEURAL LINK // " + self.activity)
        painter.setPen(QColor("#769da7"))
        painter.drawText(rect.right() - 94, 19, f"{elapsed:02d}s  LIVE")
        count = max(18, (self.width() - 28) // 12)
        baseline = 42
        for index in range(count):
            x = 13 + index * 12
            travelling = (math.sin(self.phase * 2.2 - index * 0.42) + 1) / 2
            pulse = max(0.0, 1 - abs(((self.phase * 11) % count) - index) / 5)
            height = 4 + int(11 * travelling * (0.35 + pulse))
            colour = QColor(44, 211, 226, 55 + int(200 * pulse))
            painter.setPen(QPen(colour, 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(x, baseline - height // 2, x, baseline + height // 2)
        scan_x = 8 + int((self.phase * 70) % max(1, self.width() - 16))
        painter.setPen(QPen(QColor(107, 245, 255, 150), 1))
        painter.drawLine(scan_x, 25, scan_x, 53)


def rich_text(text: str) -> str:
    escaped = html.escape(text.strip())
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)
    escaped = escaped.replace("$$", "")
    escaped = re.sub(r"(?<!\w)\$(.+?)\$(?!\w)", r"<span style='color:#8be8ef;font-family:Consolas'>\1</span>", escaped)
    lines = []
    for line in escaped.splitlines():
        heading_match = re.match(r"^#{1,4}\s+(.+)$", line)
        if heading_match:
            lines.append(f"<div style='color:#e9fcff;font-size:17px;font-weight:600;margin-top:8px'>{heading_match.group(1)}</div>")
        elif line.strip() == "$$":
            continue
        elif re.match(r"^\s*[-*]\s+", line):
            lines.append(re.sub(r"^(\s*)[-*]\s+", r"\1•  ", line) + "<br>")
        elif line.startswith("&gt;"):
            lines.append(f"<span style='color:#9fbfc8;font-style:italic'>{line[4:].strip()}</span><br>")
        else:
            lines.append(line + "<br>")
    rendered = "".join(lines)
    return re.sub(
        r"(https?://[^\s<]+)",
        r"<a href='\1' style='color:#55d6e7'>\1</a>",
        rendered,
    )


def card() -> tuple[QFrame, QVBoxLayout]:
    frame = TechCard()
    frame.setObjectName("card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(18, 18, 18, 18)
    layout.setSpacing(11)
    return frame, layout


def heading(title: str, subtitle: str) -> QVBoxLayout:
    layout = QVBoxLayout()
    layout.setSpacing(4)
    name = QLabel(title.upper())
    name.setObjectName("pageTitle")
    detail = QLabel(subtitle)
    detail.setObjectName("muted")
    detail.setWordWrap(True)
    layout.addWidget(name)
    layout.addWidget(detail)
    return layout


class ControlCenter(QMainWindow):
    def __init__(self, controller) -> None:
        super().__init__()
        self.controller = controller
        self._live_text = {"assistant": "", "tutor": ""}
        self.setWindowTitle("JARVIS — Control Centre")
        self.resize(1240, 800)
        self.setMinimumSize(960, 650)
        root = TechCanvas()
        root.setObjectName("appRoot")
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._sidebar())
        self.pages = QStackedWidget()
        self.pages.addWidget(self._assistant_page())
        self.pages.addWidget(self._computer_page())
        self.pages.addWidget(self._tutor_page())
        self.pages.addWidget(self._workspace_page())
        self.pages.addWidget(self._tools_page())
        outer.addWidget(self.pages, 1)
        self.setStyleSheet(APP_STYLE)

        controller.interaction_started.connect(self._interaction_started)
        controller.interaction_token.connect(self._interaction_token)
        controller.interaction_finished.connect(self._interaction_finished)
        controller.interaction_error.connect(self._interaction_error)
        controller.computer_event.connect(self._computer_event)
        controller.scan_updated.connect(self._update_scan)
        controller.voice.speaking_changed.connect(self._speaking_changed)
        self.status_timer = QTimer(self)
        self.status_timer.timeout.connect(self._refresh)
        self.status_timer.start(350)
        self._load_history()
        self._refresh()

    def _sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(248)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(14, 18, 14, 14)
        layout.setSpacing(5)
        brand_row = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(QPixmap(str(Path(__file__).resolve().parent / "assets" / "icon.png")).scaled(35, 35, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        brand_row.addWidget(logo)
        brand = QLabel("JARVIS")
        brand.setObjectName("brand")
        brand_row.addWidget(brand)
        brand_row.addStretch()
        layout.addLayout(brand_row)
        layout.addSpacing(12)

        new_session = QPushButton("＋  New session")
        new_session.setObjectName("sidebarAction")
        new_session.clicked.connect(self._new_session)
        layout.addWidget(new_session)
        search = QPushButton("⌕  Search conversation")
        search.setObjectName("sidebarAction")
        search.clicked.connect(self._toggle_search)
        layout.addWidget(search)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Find in current conversation…")
        self.search_input.returnPressed.connect(self._search_chat)
        self.search_input.hide()
        layout.addWidget(self.search_input)

        section = QLabel("WORKSPACE")
        section.setObjectName("section")
        layout.addWidget(section)
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        for index, label in enumerate(("◉  Assistant", "▷  Computer use", "◇  Tutor", "▣  Screen vision", "⚙  Tools")):
            button = QPushButton(label)
            button.setObjectName("nav")
            button.setCheckable(True)
            button.clicked.connect(lambda checked=False, page=index: self.pages.setCurrentIndex(page))
            self.nav_group.addButton(button, index)
            layout.addWidget(button)
            if index == 0:
                button.setChecked(True)

        recent = QLabel("RECENT PROMPTS")
        recent.setObjectName("section")
        layout.addWidget(recent)
        self.recent_layout = QVBoxLayout()
        self.recent_layout.setSpacing(1)
        layout.addLayout(self.recent_layout)
        self._refresh_recent_prompts()
        layout.addStretch()

        self.activity = QLabel("●  ONLINE")
        self.activity.setObjectName("eyebrow")
        self.activity.setWordWrap(True)
        layout.addWidget(self.activity)
        self.mode_status = QLabel()
        self.mode_status.setObjectName("muted")
        self.mode_status.setWordWrap(True)
        layout.addWidget(self.mode_status)
        hud = QPushButton("Open HUD   ·   Ctrl+End")
        hud.clicked.connect(self.controller.toggle_hud)
        layout.addWidget(hud)
        settings = QPushButton("Settings & personalisation")
        settings.clicked.connect(self.controller.show_settings)
        layout.addWidget(settings)
        return sidebar

    def _new_session(self) -> None:
        if any(worker.isRunning() for worker in self.controller.workers):
            self.mode_status.setText("Finish or stop the current task before starting a new session.")
            return
        self.controller.service.memory.start_new_session()
        self.controller.voice.stop_speaking()
        self._clear_live("assistant")
        self._clear_live("tutor")
        self.chat.clear()
        self.tutor_chat.clear()
        self._load_history()
        self._append_message(self.tutor_chat, "TUTOR", "New tutor session ready. Choose an approach and tell me what you want to learn.")
        self._refresh_recent_prompts()
        self.pages.setCurrentIndex(0)
        self.nav_group.button(0).setChecked(True)
        self.input.setFocus()

    def _toggle_search(self) -> None:
        visible = not self.search_input.isVisible()
        self.search_input.setVisible(visible)
        if visible:
            self.search_input.setFocus()

    def _search_chat(self) -> None:
        text = self.search_input.text().strip()
        if not text:
            return
        browser = self.tutor_chat if self.pages.currentIndex() == 1 else self.chat
        browser.moveCursor(QTextCursor.MoveOperation.Start)
        if not browser.find(text):
            self.mode_status.setText(f"No conversation match for ‘{text}’.")
        else:
            self.mode_status.setText(f"Found ‘{text}’ in the conversation.")

    def _reuse_prompt(self, text: str) -> None:
        self.pages.setCurrentIndex(0)
        self.nav_group.button(0).setChecked(True)
        self.input.setText(text)
        self.input.setFocus()

    def _refresh_recent_prompts(self) -> None:
        while self.recent_layout.count():
            item = self.recent_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        prompts = []
        for item in reversed(self.controller.service.memory.recent_messages(40)):
            if item["role"] == "user" and item["content"] not in prompts:
                prompts.append(item["content"])
        for text in prompts[:4]:
            summary = text.replace("\n", " ")[:34]
            button = QPushButton(summary + ("…" if len(text) > 34 else ""))
            button.setObjectName("recent")
            button.setToolTip(text)
            button.clicked.connect(lambda checked=False, prompt=text: self._reuse_prompt(prompt))
            self.recent_layout.addWidget(button)

    def _page(self, title: str, subtitle: str) -> tuple[QWidget, QVBoxLayout]:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("scrollBody")
        layout = QVBoxLayout(body)
        layout.setContentsMargins(28, 25, 28, 25)
        layout.setSpacing(18)
        layout.addLayout(heading(title, subtitle))
        scroll.setWidget(body)
        wrapper = QWidget()
        wrapper.setObjectName("appRoot")
        wrapper_layout = QVBoxLayout(wrapper)
        wrapper_layout.setContentsMargins(0, 0, 0, 0)
        wrapper_layout.addWidget(scroll)
        return wrapper, layout

    def _assistant_page(self) -> QWidget:
        page, layout = self._page(
            "Assistant",
            "A real conversation with your desktop copilot. Chat normally or use an explicit command.",
        )
        content = QHBoxLayout()
        content.setSpacing(18)
        visual_card, visual_layout = card()
        visual_card.setFixedWidth(310)
        mode_label = QLabel("AI MODE")
        mode_label.setObjectName("eyebrow")
        visual_layout.addWidget(mode_label)
        self.persona = QComboBox()
        for key in PERSONA_ORDER:
            self.persona.addItem(PERSONAS[key].name, key)
        selected = config.settings.persona if config.settings.persona in PERSONAS else "jarvis"
        self.persona.setCurrentIndex(PERSONA_ORDER.index(selected))
        self.persona.currentIndexChanged.connect(self._persona_changed)
        visual_layout.addWidget(self.persona)
        self.visualizer = Visualizer()
        self.visualizer.setMinimumSize(215, 215)
        self.visualizer.setMaximumSize(240, 240)
        visual_layout.addWidget(self.visualizer, 0, Qt.AlignmentFlag.AlignCenter)
        self.persona_description = QLabel()
        self.persona_description.setObjectName("muted")
        self.persona_description.setWordWrap(True)
        self.persona_description.setStyleSheet("font-size: 15px; color: #a8c8d1;")
        visual_layout.addWidget(self.persona_description)
        self.persona_voice = QLabel()
        self.persona_voice.setObjectName("eyebrow")
        self.persona_voice.setWordWrap(True)
        visual_layout.addWidget(self.persona_voice)
        self.preview_button = QPushButton("Preview voice")
        self.preview_button.clicked.connect(self.controller.voice.preview)
        visual_layout.addWidget(self.preview_button)
        self.mic_button = QPushButton("Microphone: off")
        self.mic_button.clicked.connect(self.controller.toggle_microphone)
        visual_layout.addWidget(self.mic_button)
        self.voice_button = QPushButton("Voice output: on")
        self.voice_button.clicked.connect(self._toggle_voice)
        visual_layout.addWidget(self.voice_button)
        self.conversation_button = QPushButton("Conversation mode: off")
        self.conversation_button.setToolTip("Continuous natural follow-ups while the microphone is enabled; no wake phrase required")
        self.conversation_button.clicked.connect(self._toggle_conversation)
        visual_layout.addWidget(self.conversation_button)
        visual_layout.addStretch()
        content.addWidget(visual_card)

        chat_card, chat_layout = card()
        chat_title = QLabel("CONVERSATION")
        chat_title.setObjectName("eyebrow")
        chat_layout.addWidget(chat_title)
        self.assistant_progress = NeuralProgress()
        self.assistant_progress.set_active(False)
        chat_layout.addWidget(self.assistant_progress)
        self.assistant_stream = QTextBrowser()
        self.assistant_stream.setObjectName("liveResponse")
        self.assistant_stream.setMaximumHeight(160)
        self.assistant_stream.hide()
        chat_layout.addWidget(self.assistant_stream)
        self.chat = QTextBrowser()
        self.chat.setOpenExternalLinks(True)
        self.chat.setMinimumWidth(430)
        chat_layout.addWidget(self.chat, 1)
        input_row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Ask anything, or type a command such as ‘research the water cycle’…")
        self.input.returnPressed.connect(self._send)
        input_row.addWidget(self.input, 1)
        send = QPushButton("Send")
        send.setObjectName("primary")
        send.clicked.connect(self._send)
        input_row.addWidget(send)
        chat_layout.addLayout(input_row)
        content.addWidget(chat_card, 1)
        layout.addLayout(content, 1)
        self._persona_changed()
        return page

    def _computer_page(self) -> QWidget:
        page, layout = self._page(
            "Live Computer Use",
            "Watch JARVIS scan, click, type, and navigate your apps live. Type a new instruction at any time to steer the current task.",
        )
        controls_card, controls_layout = card()
        task_row = QHBoxLayout()
        self.computer_input = QLineEdit()
        self.computer_input.setPlaceholderText("Describe a desktop task, e.g. ‘Open the File menu and choose New’…")
        self.computer_input.returnPressed.connect(self._start_computer)
        task_row.addWidget(self.computer_input, 1)
        self.computer_start = QPushButton("Start live session")
        self.computer_start.setObjectName("primary")
        self.computer_start.clicked.connect(self._start_computer)
        task_row.addWidget(self.computer_start)
        controls_layout.addLayout(task_row)
        options_row = QHBoxLayout()
        options_row.addWidget(QLabel("Action speed"))
        self.computer_speed = QComboBox()
        self.computer_speed.addItem("Deliberate — stronger model", "deliberate")
        self.computer_speed.addItem("Balanced — fast model", "balanced")
        self.computer_speed.addItem("Fast — shortest waits", "fast")
        self.computer_speed.setCurrentIndex(max(0, self.computer_speed.findData(config.settings.computer_speed)))
        options_row.addWidget(self.computer_speed, 1)
        self.computer_mouse_override = QCheckBox("Stop when I move the mouse")
        self.computer_mouse_override.setChecked(config.settings.computer_mouse_override)
        options_row.addWidget(self.computer_mouse_override)
        self.computer_pause = QPushButton("Pause")
        self.computer_pause.clicked.connect(self._pause_resume)
        options_row.addWidget(self.computer_pause)
        computer_stop = QPushButton("Emergency Stop")
        computer_stop.setObjectName("danger")
        computer_stop.clicked.connect(self.controller.emergency_stop)
        options_row.addWidget(computer_stop)
        controls_layout.addLayout(options_row)
        layout.addWidget(controls_card)

        live_card, live_layout = card()
        status_row = QHBoxLayout()
        status_row.addWidget(self._small_title("LIVE ACTIONS"))
        status_row.addStretch()
        self.computer_status = QLabel("Ready")
        self.computer_status.setObjectName("muted")
        status_row.addWidget(self.computer_status)
        live_layout.addLayout(status_row)
        self.computer_progress = NeuralProgress()
        self.computer_progress.set_active(False)
        live_layout.addWidget(self.computer_progress)
        self.computer_log = QTextBrowser()
        self.computer_log.setMinimumHeight(320)
        live_layout.addWidget(self.computer_log, 1)
        self.computer_approval = QLabel()
        self.computer_approval.setWordWrap(True)
        self.computer_approval.hide()
        live_layout.addWidget(self.computer_approval)
        approval_row = QHBoxLayout()
        self.computer_approve = QPushButton("Approve this action")
        self.computer_approve.setObjectName("primary")
        self.computer_approve.clicked.connect(lambda: self._approve_computer(True))
        self.computer_deny = QPushButton("Deny and stop")
        self.computer_deny.setObjectName("danger")
        self.computer_deny.clicked.connect(lambda: self._approve_computer(False))
        approval_row.addWidget(self.computer_approve)
        approval_row.addWidget(self.computer_deny)
        approval_row.addStretch()
        live_layout.addLayout(approval_row)
        self.computer_approve.hide()
        self.computer_deny.hide()
        note = QLabel("OCR targets are verified before clicking. Approvals for sensitive actions can be disabled in Settings. Ctrl+Shift+End always stops automated input.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        live_layout.addWidget(note)
        layout.addWidget(live_card, 1)
        return page

    def _tutor_page(self) -> QWidget:
        page, layout = self._page(
            "Tutor",
            "Learn step by step in a dedicated teaching workspace. Your assessed work remains under your control.",
        )
        options_card, options_layout = card()
        options_row = QHBoxLayout()
        self.tutor_mode = QComboBox()
        self.tutor_mode.addItems(("Explain", "Socratic", "Worked example", "Practice", "Hint", "Check my work"))
        self.tutor_mode.setToolTip("Choose how the tutor should guide this conversation")
        self.subject = QComboBox()
        self.subject.setEditable(True)
        self.subject.addItems(("General", "Mathematics", "English", "Science", "Biology", "Chemistry", "Physics", "History", "Geography", "Computer Science", "Languages"))
        self.level = QLineEdit()
        self.level.setPlaceholderText("Level (optional), e.g. Year 9 or GCSE")
        self.level.setMaximumWidth(260)
        options_row.addWidget(QLabel("Approach"))
        options_row.addWidget(self.tutor_mode, 1)
        options_row.addWidget(QLabel("Subject"))
        options_row.addWidget(self.subject, 1)
        options_row.addWidget(self.level)
        options_layout.addLayout(options_row)
        layout.addWidget(options_card)

        tutor_card, tutor_layout = card()
        self.tutor_progress = NeuralProgress()
        self.tutor_progress.set_active(False)
        tutor_layout.addWidget(self.tutor_progress)
        self.tutor_stream = QTextBrowser()
        self.tutor_stream.setObjectName("liveResponse")
        self.tutor_stream.setMaximumHeight(160)
        self.tutor_stream.hide()
        tutor_layout.addWidget(self.tutor_stream)
        self.tutor_chat = QTextBrowser()
        self.tutor_chat.setOpenExternalLinks(True)
        self.tutor_chat.setMinimumHeight(340)
        tutor_layout.addWidget(self.tutor_chat, 1)
        self.tutor_input = QLineEdit()
        self.tutor_input.setPlaceholderText("Enter a topic, question, your working, or an answer to a practice question…")
        self.tutor_input.returnPressed.connect(self._send_tutor)
        tutor_layout.addWidget(self.tutor_input)
        actions = QHBoxLayout()
        use_scan = QPushButton("Use scanned question")
        use_scan.clicked.connect(self._use_scanned_question)
        actions.addWidget(use_scan)
        scan = QPushButton("Scan screen")
        scan.clicked.connect(self.controller.start_scan)
        actions.addWidget(scan)
        actions.addStretch()
        tutor_send = QPushButton("Start learning")
        tutor_send.setObjectName("primary")
        tutor_send.clicked.connect(self._send_tutor)
        actions.addWidget(tutor_send)
        tutor_layout.addLayout(actions)
        layout.addWidget(tutor_card, 1)
        self._append_message(
            self.tutor_chat,
            "TUTOR",
            "Choose an approach and tell me what you want to learn. In Practice mode I’ll ask one question at a time; in Socratic mode I’ll guide you with questions rather than simply giving the solution.",
        )
        return page

    def _workspace_page(self) -> QWidget:
        page, layout = self._page(
            "Workspace",
            "Live screen understanding and verified research results from the shared JARVIS backend.",
        )
        toolbar = QHBoxLayout()
        scan = QPushButton("Scan current screen")
        scan.setObjectName("primary")
        scan.clicked.connect(self.controller.start_scan)
        toolbar.addWidget(scan)
        research = QPushButton("Research detected question")
        research.clicked.connect(self._research_question)
        toolbar.addWidget(research)
        toolbar.addStretch()
        layout.addLayout(toolbar)
        info_card, info_layout = card()
        self.active_window = QLabel("Not scanned")
        self.active_window.setWordWrap(True)
        info_layout.addWidget(self._small_title("ACTIVE WINDOW / URL"))
        info_layout.addWidget(self.active_window)
        info_layout.addWidget(self._small_title("DETECTED QUESTION"))
        self.question = QTextBrowser()
        self.question.setMaximumHeight(150)
        info_layout.addWidget(self.question)
        info_layout.addWidget(self._small_title("DETECTED OPTIONS"))
        self.options = QLabel("None")
        self.options.setWordWrap(True)
        info_layout.addWidget(self.options)
        self.confidence = QLabel("OCR confidence unavailable")
        self.confidence.setObjectName("muted")
        info_layout.addWidget(self.confidence)
        layout.addWidget(info_card)
        sources_card, sources_layout = card()
        sources_layout.addWidget(self._small_title("VERIFIED RESEARCH SOURCES"))
        self.sources = QTextBrowser()
        self.sources.setOpenExternalLinks(True)
        self.sources.setMinimumHeight(150)
        sources_layout.addWidget(self.sources)
        layout.addWidget(sources_card)
        layout.addStretch()
        return page

    def _tools_page(self) -> QWidget:
        page, layout = self._page(
            "Tools",
            "Create real files, research the live web, manage the HUD, and control automation from one place.",
        )
        create_card, create_layout = card()
        create_layout.addWidget(self._small_title("CREATE & RESEARCH"))
        self.topic = QLineEdit()
        self.topic.setPlaceholderText("Topic or document brief, e.g. a poster about the water cycle")
        create_layout.addWidget(self.topic)
        row = QHBoxLayout()
        for label, callback in (
            ("Create poster", lambda: self._tool_command("make a poster about ")),
            ("Create Word / PDF", lambda: self._tool_command("create a document about ")),
            ("Create Google Doc", lambda: self._tool_command("create a google doc about ")),
            ("Live research", lambda: self._tool_command("research ")),
        ):
            button = QPushButton(label)
            button.clicked.connect(callback)
            row.addWidget(button)
        create_layout.addLayout(row)
        open_documents = QPushButton("Open Documents folder")
        open_documents.clicked.connect(lambda: os.startfile(str(OUTPUT_DIR)))
        create_layout.addWidget(open_documents)
        layout.addWidget(create_card)

        system_card, system_layout = card()
        system_layout.addWidget(self._small_title("SYSTEM & SAFETY"))
        grid = QHBoxLayout()
        for label, callback in (
            ("Scan screen", self.controller.start_scan),
            ("Show / hide HUD", self.controller.toggle_hud),
            ("Diagnostics", self.controller.show_diagnostics),
            ("Settings", self.controller.show_settings),
        ):
            button = QPushButton(label)
            button.clicked.connect(callback)
            grid.addWidget(button)
        system_layout.addLayout(grid)
        controls = QHBoxLayout()
        self.pause_button = QPushButton("Pause / resume")
        self.pause_button.clicked.connect(self._pause_resume)
        controls.addWidget(self.pause_button)
        stop = QPushButton("Emergency Stop")
        stop.setObjectName("danger")
        stop.clicked.connect(self.controller.emergency_stop)
        controls.addWidget(stop)
        controls.addStretch()
        system_layout.addLayout(controls)
        note = QLabel("Screen capture and automated input display activity indicators. Emergency Stop also works globally with Ctrl+Shift+End.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        system_layout.addWidget(note)
        layout.addWidget(system_card)
        layout.addStretch()
        return page

    @staticmethod
    def _small_title(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("eyebrow")
        return label

    def _send(self) -> None:
        text = self.input.text().strip()
        if text:
            self.input.clear()
            self.controller.submit_command(text)

    def _send_tutor(self) -> None:
        text = self.tutor_input.text().strip()
        if not text:
            return
        subject = self.subject.currentText().strip()
        level = self.level.text().strip()
        context = f"Subject: {subject}."
        if level:
            context += f" Learner level: {level}."
        self.tutor_input.clear()
        self.controller.submit_tutor(f"{context}\n{text}", self.tutor_mode.currentText())

    def _tool_command(self, prefix: str) -> None:
        topic = self.topic.text().strip()
        if not topic:
            self.topic.setFocus()
            return
        self.controller.submit_command(prefix + topic)
        self.pages.setCurrentIndex(0)
        self.nav_group.button(0).setChecked(True)

    def _start_computer(self) -> None:
        task = self.computer_input.text().strip()
        if not task:
            self.computer_input.setFocus()
            return
        config.save(
            computer_speed=self.computer_speed.currentData(),
            computer_mouse_override=self.computer_mouse_override.isChecked(),
        )
        self.computer_input.clear()
        self.controller.submit_computer_task(task)

    def _approve_computer(self, approved: bool) -> None:
        self.controller.service.approve_computer(approved)
        self.computer_approve.hide()
        self.computer_deny.hide()
        self.computer_approval.hide()
        self.computer_status.setText("Approved" if approved else "Denied")

    def _computer_event(self, kind: str, message: str) -> None:
        if kind == "task":
            self.computer_log.clear()
            self._append_message(self.computer_log, "YOU", message)
            self.computer_status.setText("Starting live session")
            self.computer_progress.set_active(True, "COMPUTER USE")
            return
        if kind == "steering":
            self._append_message(self.computer_log, "STEERING", message)
            self.computer_status.setText("Instruction queued for the next step")
            return
        if kind == "status":
            self.computer_status.setText(message)
            self._append_message(self.computer_log, "LIVE", message)
            self.computer_progress.set_active(True, message)
            return
        if kind == "approval":
            self.computer_approval.setText(message)
            self.computer_approval.show()
            self.computer_approve.show()
            self.computer_deny.show()
            self._append_message(self.computer_log, "APPROVAL", message)
            return
        self.computer_approve.hide()
        self.computer_deny.hide()
        self.computer_approval.hide()
        self.computer_progress.set_active(False)
        self.computer_status.setText("Ready" if kind == "finished" else "Needs attention")
        self._append_message(self.computer_log, "JARVIS" if kind == "finished" else "SYSTEM", message)

    def _research_question(self) -> None:
        scan = self.controller.service.last_scan
        if scan and scan.question:
            self.controller.submit_command("research " + scan.question)
        else:
            self.controller.start_scan()

    def _use_scanned_question(self) -> None:
        scan = self.controller.service.last_scan
        if scan and scan.question:
            self.tutor_input.setText(scan.question)
            self.tutor_input.setFocus()
        else:
            self.controller.start_scan()

    def _persona_changed(self) -> None:
        key = self.persona.currentData() or "jarvis"
        persona = get_persona(key)
        config.save(persona=key, neural_voice=persona.voice)
        self.persona_description.setText(persona.description)
        self.persona_voice.setText(persona.voice + "  ·  " + config.settings.voice_engine.upper())
        self.mode_status.setText(f"{persona.name}\n{persona.expansion}")
        self.controller.voice.stop_speaking()

    def _toggle_voice(self) -> None:
        config.save(voice_enabled=not config.settings.voice_enabled)
        if not config.settings.voice_enabled:
            self.controller.voice.stop_speaking()
        self._refresh()

    def _toggle_conversation(self) -> None:
        enabled = not config.settings.conversation_mode
        config.save(conversation_mode=enabled)
        if enabled and not self.controller.voice._listening:
            self.controller.toggle_microphone()
        self._refresh()

    def _pause_resume(self) -> None:
        if self.controller.service.paused:
            self.controller.submit_command("resume")
        else:
            self.controller.pause()
        self._refresh()

    def _clear_live(self, channel: str) -> None:
        if channel not in self._live_text:
            return
        stream = self.tutor_stream if channel == "tutor" else self.assistant_stream
        self._live_text[channel] = ""
        stream.clear()
        stream.hide()

    def _interaction_token(self, channel: str, token: str) -> None:
        if channel not in self._live_text:
            return
        stream = self.tutor_stream if channel == "tutor" else self.assistant_stream
        if not self._live_text[channel]:
            stream.show()
        self._live_text[channel] += token
        cursor = stream.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        stream.setTextCursor(cursor)
        stream.insertPlainText(token)
        stream.verticalScrollBar().setValue(stream.verticalScrollBar().maximum())

    def _interaction_started(self, channel: str, message: str) -> None:
        self._clear_live(channel)
        target = self.tutor_chat if channel == "tutor" else self.chat if channel == "assistant" else None
        if target is not None:
            self._append_message(target, "YOU", message)

    def _interaction_finished(self, channel: str, result: object) -> None:
        if channel not in {"assistant", "tutor"}:
            return
        self._clear_live(channel)
        target = self.tutor_chat if channel == "tutor" else self.chat
        self._append_message(target, get_persona(config.settings.persona).name, result.get("answer", "No response."))
        self._refresh_recent_prompts()
        if isinstance(result.get("scan"), ScreenAnalysis):
            self._update_scan(result["scan"])
        if "sources" in result:
            self._update_sources(result["sources"])

    def _interaction_error(self, channel: str, message: str) -> None:
        if channel in {"assistant", "tutor"}:
            self._clear_live(channel)
            target = self.tutor_chat if channel == "tutor" else self.chat
            self._append_message(target, "SYSTEM", "The action could not be completed. " + message)

    def _append_message(self, browser: QTextBrowser, speaker: str, message: str) -> None:
        browser.append(
            f"<div style='margin:8px 0'><span style='color:#55d6e7;font-weight:600'>{html.escape(speaker)}</span><br>"
            f"<span style='color:#d9e8ef'>{rich_text(message)}</span></div>"
        )
        browser.verticalScrollBar().setValue(browser.verticalScrollBar().maximum())

    def _load_history(self) -> None:
        history = self.controller.service.memory.recent_messages(20)
        if not history:
            self._append_message(self.chat, "J.A.R.V.I.S.", "Control Centre online. We can chat naturally, work through a problem, research a topic, or use one of the desktop tools.")
            return
        for item in history:
            self._append_message(
                self.chat,
                "YOU" if item["role"] == "user" else get_persona(config.settings.persona).name,
                item["content"],
            )

    def _update_scan(self, scan: ScreenAnalysis) -> None:
        self.active_window.setText(scan.url or scan.website or scan.window_title or "Unknown")
        self.question.setPlainText(scan.question or scan.all_text[:12000] or "No readable question detected")
        self.options.setText("\n".join(scan.options) if scan.options else "No standard answer options detected")
        if scan.regions:
            confidence = sum(region.confidence for region in scan.regions) / len(scan.regions)
            self.confidence.setText(f"{confidence:.0f}% average OCR confidence · {len(scan.regions)} text regions · not answer confidence")
        else:
            self.confidence.setText("No readable text detected")

    def _update_sources(self, sources: list[ResearchResult]) -> None:
        self.sources.setHtml("<br><br>".join(
            f"<a href='{html.escape(source.url, quote=True)}' style='color:#55d6e7'>{html.escape(source.title)}</a>"
            + ("<br>Page read error: " + html.escape(source.error) if source.error else "")
            for source in sources
        ))

    def _speaking_changed(self, speaking: bool) -> None:
        if speaking:
            self.visualizer.set_mode("SPEAKING")
        elif self.controller.active and not self.controller.service.paused:
            self.visualizer.set_mode("ONLINE")

    def _refresh(self) -> None:
        service = self.controller.service
        active = self.controller.active and not service.paused
        self.activity.setText(("●  " + service.activity.upper()) if active else "●  PAUSED / OFFLINE")
        self.mic_button.setText("Microphone: on" if self.controller.voice._listening else "Microphone: off")
        self.voice_button.setText("Voice output: on" if config.settings.voice_enabled else "Voice output: off")
        self.conversation_button.setText("Conversation mode: on" if config.settings.conversation_mode else "Conversation mode: off")
        self.pause_button.setText("Resume" if service.paused else "Pause")
        channels = {
            getattr(worker, "channel", "assistant")
            for worker in self.controller.workers
            if worker.isRunning()
        }
        self.assistant_progress.set_active("assistant" in channels, service.activity)
        self.tutor_progress.set_active("tutor" in channels, service.activity)
        computer_running = "computer" in channels
        self.computer_progress.set_active(computer_running, service.activity)
        self.computer_start.setText("Steer current session" if computer_running else "Start live session")
        self.computer_pause.setText("Resume" if service.paused else "Pause")
        if self.controller.voice.speaking:
            self.visualizer.set_mode("SPEAKING")
        elif service.activity != "Online":
            self.visualizer.set_mode("THINKING")
        elif self.controller.voice._listening:
            self.visualizer.set_mode("LISTENING")
        else:
            self.visualizer.set_mode("ONLINE" if active else "STOPPED")
        if self.controller.service.last_sources and not self.sources.toPlainText():
            self._update_sources(self.controller.service.last_sources)
        if self.controller.service.last_scan and self.active_window.text() == "Not scanned":
            self._update_scan(self.controller.service.last_scan)

    def closeEvent(self, event: QCloseEvent) -> None:
        self.hide()
        event.ignore()
