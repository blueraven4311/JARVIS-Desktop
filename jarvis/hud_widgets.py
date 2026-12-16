from __future__ import annotations

import math
import random
from typing import Callable

from PySide6.QtCore import QDateTime, QEvent, QPoint, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizeGrip,
    QVBoxLayout,
    QWidget,
)
from .config import config


class DesktopOverlay(QWidget):
    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("JARVIS_BACKGROUND")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.phase = 0.0
        self.mode = "ONLINE"
        rng = random.Random(42)
        self.nodes = [(rng.random(), rng.random(), rng.random() * 6.28) for _ in range(48)]
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._advance)
        self.timer.start(40)

    def set_geometry(self, geometry) -> None:
        self.setGeometry(geometry)

    def set_mode(self, mode: str) -> None:
        self.mode = mode

    def _advance(self) -> None:
        if not config.settings.animations_enabled:
            return
        self.phase += 0.035
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width, height = self.width(), self.height()
        painter.fillRect(self.rect(), QColor(0, 12, 25, 20))
        accent = QColor(255, 70, 95) if self.mode == "STOPPED" else QColor(config.settings.accent_colour)
        grid = QColor(accent.red(), accent.green(), accent.blue(), 10)
        painter.setPen(QPen(grid, 1))
        for x in range(0, width, 90):
            painter.drawLine(x, 0, x, height)
        for y in range(0, height, 90):
            painter.drawLine(0, y, width, y)

        scan_y = int((self.phase * 55) % (height + 160)) - 80
        gradient = QLinearGradient(0, scan_y - 55, 0, scan_y + 55)
        gradient.setColorAt(0, QColor(accent.red(), accent.green(), accent.blue(), 0))
        gradient.setColorAt(0.5, QColor(accent.red(), accent.green(), accent.blue(), 24))
        gradient.setColorAt(1, QColor(accent.red(), accent.green(), accent.blue(), 0))
        painter.fillRect(0, scan_y - 55, width, 110, gradient)
        painter.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 50), 1))
        painter.drawLine(0, scan_y, width, scan_y)

        cursor = self.mapFromGlobal(QCursor.pos())
        points = []
        for nx, ny, offset in self.nodes:
            pulse = math.sin(self.phase + offset) * 7
            point = QPoint(int(nx * width + pulse), int(ny * height + pulse * 0.4))
            points.append(point)
            distance = math.hypot(point.x() - cursor.x(), point.y() - cursor.y())
            alpha = max(12, int(100 - distance / 4)) if distance < 350 else 18
            painter.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), alpha), 1))
            painter.drawEllipse(point, 2, 2)
            if distance < 230:
                painter.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), alpha // 2), 1))
                painter.drawLine(point, cursor)

        for radius, alpha in ((54, 110), (75, 60), (105, 30)):
            rect = QRectF(cursor.x() - radius, cursor.y() - radius, radius * 2, radius * 2)
            painter.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), alpha), 1.4))
            start = int((self.phase * 40 + radius * 3) * 16)
            painter.drawArc(rect, start, 95 * 16)
            painter.drawArc(rect, start + 180 * 16, 45 * 16)

        painter.setPen(QColor(accent.red(), accent.green(), accent.blue(), 220))
        painter.setFont(QFont("Consolas", 22, QFont.Weight.Bold))
        painter.drawText(QRectF(0, 16, width, 36), Qt.AlignmentFlag.AlignCenter, QDateTime.currentDateTime().toString("hh:mm:ss"))
        painter.setFont(QFont("Consolas", 9))
        painter.setPen(QColor(accent.red(), accent.green(), accent.blue(), 150))
        painter.drawText(
            QRectF(0, 51, width, 24),
            Qt.AlignmentFlag.AlignCenter,
            QDateTime.currentDateTime().toString("dddd, dd MMMM yyyy") + "   //   JARVIS DESKTOP LINK",
        )
        painter.setFont(QFont("Consolas", 8))
        painter.drawText(24, height - 26, "INTERACTIVE DESKTOP // CLICK-THROUGH")
        painter.drawText(
            width - 420, height - 26,
            f"{config.settings.hotkey_toggle.upper()}  HUD    {config.settings.hotkey_stop.upper()}  STOP",
        )

        painter.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 85), 2))
        for x, y, sx, sy in ((15, 15, 1, 1), (width - 15, 15, -1, 1), (15, height - 15, 1, -1), (width - 15, height - 15, -1, -1)):
            painter.drawLine(x, y, x + sx * 90, y)
            painter.drawLine(x, y, x, y + sy * 55)


class Waveform(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.mode = "ONLINE"
        self.phase = 0.0
        self.setMinimumHeight(42)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._advance)
        self.timer.start(45)

    def _advance(self) -> None:
        if not config.settings.animations_enabled:
            return
        self.phase += 0.12
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        centre = self.height() / 2
        count = max(20, self.width() // 8)
        for index in range(count):
            x = 4 + index * (self.width() - 8) / max(1, count - 1)
            envelope = math.sin(math.pi * index / max(1, count - 1))
            amplitude = (math.sin(self.phase + index * 0.58) + 1) * 0.5
            height = 3 + envelope * amplitude * (self.height() - 10)
            colour = QColor(255, 80, 100) if self.mode == "STOPPED" else QColor(config.settings.accent_colour)
            colour.setAlpha(190)
            painter.setPen(QPen(colour, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(int(x), int(centre - height / 2), int(x), int(centre + height / 2))


class HudPanel(QFrame):
    def __init__(
        self,
        name: str,
        title: str,
        on_geometry: Callable[[str, list[int]], None],
        clear: bool = False,
    ) -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.name = name
        self.clear = clear
        self.setWindowTitle(f"JARVIS_{name.upper()}")
        self.setObjectName("hudPanel")
        self.on_geometry = on_geometry
        self._drag_position = None
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.apply_theme()
        main = QVBoxLayout(self)
        main.setContentsMargins(10, 7, 10, 8)
        main.setSpacing(6)
        bar = QHBoxLayout()
        title_label = QLabel(title)
        title_label.setObjectName("panelTitle")
        bar.addWidget(title_label)
        bar.addStretch()
        hide = QPushButton("×")
        hide.setToolTip(f"Hide this panel. {config.settings.hotkey_toggle} restores the full HUD.")
        hide.setFixedSize(27, 23)
        hide.clicked.connect(self.hide)
        bar.addWidget(hide)
        main.addLayout(bar)
        title_label.installEventFilter(self)
        self.content = QVBoxLayout()
        self.content.setSpacing(5)
        main.addLayout(self.content, 1)
        bottom = QHBoxLayout()
        bottom.addStretch()
        grip = QSizeGrip(self)
        grip.setFixedSize(14, 14)
        bottom.addWidget(grip)
        main.addLayout(bottom)

    def apply_theme(self) -> None:
        accent = QColor(config.settings.accent_colour)
        hover = accent.lighter(125).name()
        dark = accent.darker(165).name()
        self.setStyleSheet(
            f"QFrame#hudPanel {{ background: transparent; border: none; }}"
            f"QWidget {{ color: #d2f4fa; font-family: 'Segoe UI'; font-size: 13px; }}"
            f"QLabel#panelTitle {{ color: {accent.name()}; font-family: Consolas; font-size: 13px; font-weight: bold; }}"
            f"QLabel#muted {{ color: #8fc3cf; font-family: Consolas; font-size: 10px; }}"
            f"QLabel#value {{ color: #effdff; font-size: 13px; }}"
            f"QLineEdit, QTextBrowser, QComboBox, QDoubleSpinBox {{ background: rgba(1,12,22,238); border: 1px solid {dark}; border-radius: 4px; padding: 7px; color: #effdff; font-size: 13px; }}"
            f"QPushButton {{ background: rgba(5,57,75,240); border: 1px solid {accent.name()}; border-radius: 4px; padding: 8px; color: #e6fcff; font-family: Consolas; font-size: 11px; font-weight: bold; }}"
            f"QPushButton:hover {{ background: {dark}; border-color: {hover}; color: white; }}"
            f"QPushButton#stop {{ background: #871c31; border-color: #ff6a7e; }}"
            f"QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid {accent.name()}; background: #071823; }}"
            f"QCheckBox::indicator:checked {{ background: {accent.name()}; }}"
            f"QScrollBar:vertical {{ background: #06131e; width: 8px; }}"
            f"QScrollBar::handle:vertical {{ background: {dark}; min-height: 22px; }}"
        )
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width, height = self.width(), self.height()
        path = QPainterPath()
        path.moveTo(20, 1)
        path.lineTo(width - 10, 1)
        path.lineTo(width - 1, 11)
        path.lineTo(width - 1, height - 20)
        path.lineTo(width - 20, height - 1)
        path.lineTo(10, height - 1)
        path.lineTo(1, height - 11)
        path.lineTo(1, 20)
        path.closeSubpath()
        accent = QColor(config.settings.accent_colour)
        if not self.clear:
            for width_pen, alpha in ((8, 12), (4, 25)):
                glow = QColor(accent)
                glow.setAlpha(alpha)
                painter.setPen(QPen(glow, width_pen))
                painter.drawPath(path)
            painter.fillPath(path, QColor(2, 16, 28, 235))
            border = QColor(accent)
            border.setAlpha(185)
            painter.setPen(QPen(border, 1.3))
            painter.drawPath(path)
            highlight = QColor(accent.lighter(135))
            highlight.setAlpha(230)
            painter.setPen(QPen(highlight, 2))
            painter.drawLine(22, 1, min(145, width // 2), 1)
            painter.drawLine(width - 1, height - 45, width - 1, height - 22)
            scan = QColor(accent)
            scan.setAlpha(9)
            painter.setPen(QPen(scan, 1))
            for y in range(28, height - 10, 6):
                painter.drawLine(10, y, width - 10, y)
        else:
            outline = QColor(accent)
            outline.setAlpha(90)
            painter.setPen(QPen(outline, 1.5))
            painter.drawLine(1, 45, 1, 15)
            painter.drawLine(1, 15, 32, 15)
            painter.drawLine(width - 32, height - 15, width - 1, height - 15)
            painter.drawLine(width - 1, height - 15, width - 1, height - 45)

    def eventFilter(self, watched, event) -> bool:
        if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            self._drag_position = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            return True
        if event.type() == QEvent.Type.MouseMove and self._drag_position is not None:
            self.move(event.globalPosition().toPoint() - self._drag_position)
            return True
        if event.type() == QEvent.Type.MouseButtonRelease and self._drag_position is not None:
            self._drag_position = None
            self._save_geometry()
            return True
        return super().eventFilter(watched, event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.isVisible():
            self._save_geometry()

    def _save_geometry(self) -> None:
        geometry = self.geometry()
        self.on_geometry(self.name, [geometry.x(), geometry.y(), geometry.width(), geometry.height()])


class ActivationOrb(QPushButton):
    def __init__(self, activate: Callable[[], None]) -> None:
        super().__init__("J", None)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.clicked.connect(activate)
        self.setWindowTitle("JARVIS_ORB")
        self.setToolTip("Activate JARVIS — Ctrl+End")
        self.setFixedSize(76, 76)
        self.setStyleSheet(
            "QPushButton { border-radius: 38px; background: rgba(3,35,50,225); color: #63edff;"
            "border: 3px solid #17d6ee; font: bold 30px Consolas; }"
            "QPushButton:hover { background: #0b687d; border-color: #b3f8ff; }"
        )
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.right() - 100, screen.bottom() - 100)
