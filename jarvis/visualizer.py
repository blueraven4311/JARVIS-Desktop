from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget
from .config import config


class Visualizer(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAutoFillBackground(False)
        self.mode = "ONLINE"
        self.angle = 0
        self.phase = 0
        self.setMinimumSize(340, 340)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._advance)
        self.timer.start(35)

    def set_mode(self, mode: str) -> None:
        self.mode = mode.upper()
        self.update()

    def _advance(self) -> None:
        if not config.settings.animations_enabled:
            return
        self.angle = (self.angle + (6 if self.mode == "BOOTING" else 3 if self.mode == "THINKING" else 1)) % 360
        self.phase += 0.09
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        centre = self.rect().center()
        radius = max(60, min(self.width(), self.height()) // 2 - 30)
        active = self.mode not in {"OFFLINE", "STOPPED"}
        base = QColor(config.settings.accent_colour) if active else QColor(80, 105, 115)
        if self.mode == "STOPPED":
            base = QColor(255, 80, 90)

        for spread, alpha in ((18, 16), (10, 28), (3, 65)):
            pen = QPen(QColor(base.red(), base.green(), base.blue(), alpha), 7)
            painter.setPen(pen)
            painter.drawEllipse(centre, radius + spread, radius + spread)

        painter.setPen(QPen(QColor(base.red(), base.green(), base.blue(), 95), 1.2))
        painter.drawEllipse(centre, radius, radius)
        painter.drawEllipse(centre, radius - 25, radius - 25)
        painter.drawEllipse(centre, radius - 55, radius - 55)

        for index in range(72):
            theta = math.radians(index * 5 + self.angle * 0.35)
            length = 11 if index % 6 == 0 else 5
            start_radius = radius + 7
            painter.setPen(QPen(QColor(base.red(), base.green(), base.blue(), 175 if index % 6 == 0 else 75), 1.5))
            painter.drawLine(
                QPointF(centre.x() + math.cos(theta) * start_radius, centre.y() + math.sin(theta) * start_radius),
                QPointF(centre.x() + math.cos(theta) * (start_radius + length), centre.y() + math.sin(theta) * (start_radius + length)),
            )

        arc_pen = QPen(base, 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(arc_pen)
        outer = QRectF(centre.x() - radius, centre.y() - radius, radius * 2, radius * 2)
        painter.drawArc(outer, int((-self.angle) * 16), 78 * 16)
        painter.drawArc(outer, int((180 - self.angle) * 16), 42 * 16)
        inner_radius = radius - 25
        inner = QRectF(
            centre.x() - inner_radius,
            centre.y() - inner_radius,
            inner_radius * 2,
            inner_radius * 2,
        )
        painter.setPen(QPen(base.lighter(130), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(inner, int(self.angle * 2 * 16), 105 * 16)

        if self.mode in {"LISTENING", "SPEAKING", "THINKING"}:
            for index in range(32):
                theta = math.radians(index * 360 / 32)
                wave = (math.sin(self.phase * 2 + index * 0.72) + 1) / 2
                length = 4 + wave * (15 if self.mode != "THINKING" else 8)
                start_radius = radius + 8
                painter.setPen(QPen(QColor(base.red(), base.green(), base.blue(), 150), 2))
                painter.drawLine(
                    QPointF(centre.x() + math.cos(theta) * start_radius, centre.y() + math.sin(theta) * start_radius),
                    QPointF(
                        centre.x() + math.cos(theta) * (start_radius + length),
                        centre.y() + math.sin(theta) * (start_radius + length),
                    ),
                )

        if self.mode == "SCANNING":
            scan_angle = math.radians(self.angle * 4)
            scan_colour = QColor(base)
            scan_colour.setAlpha(170)
            painter.setPen(QPen(scan_colour, 2))
            painter.drawLine(
                centre,
                centre + type(centre)(
                    int(math.cos(scan_angle) * (radius - 58)),
                    int(math.sin(scan_angle) * (radius - 58)),
                ),
            )
            scan_colour.setAlpha(45)
            painter.setPen(QPen(scan_colour, 1))
            for y in range(centre.y() - 40, centre.y() + 45, 8):
                painter.drawLine(centre.x() - 55, y, centre.x() + 55, y)

        core_radius = radius - 62
        core_gradient = QRadialGradient(centre, core_radius)
        core_gradient.setColorAt(0, QColor(base.red(), base.green(), base.blue(), 90))
        core_gradient.setColorAt(0.55, QColor(3, 30, 45, 230))
        core_gradient.setColorAt(1, QColor(1, 10, 20, 245))
        painter.setBrush(core_gradient)
        painter.setPen(QPen(QColor(base.red(), base.green(), base.blue(), 150), 1.4))
        painter.drawEllipse(centre, core_radius, core_radius)
        painter.setPen(base)
        painter.setFont(QFont("Consolas", 16, QFont.Weight.Bold))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.mode)
        painter.setPen(QColor(115, 188, 205))
        painter.setFont(QFont("Consolas", 8))
        label_rect = self.rect().adjusted(0, 42, 0, 0)
        painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, "J A R V I S")
