"""First-run screen: pick the language on a dark teal gradient with glass-style buttons.

Windows 10 has no real window blur, so "glass" is painted: a translucent white gradient, a light edge
and, for the chosen button, a glowing edge, a check mark and a slightly larger size.
"""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import (QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from app.config import assets_dir

BG_TOP, BG_BOTTOM = QColor("#06201f"), QColor("#0b3b3a")
ACCENT, ACCENT_LIGHT = QColor("#14b8a6"), QColor("#5eead4")
LANGUAGES = [("fa", "فارسی"), ("en", "English"), ("ckb", "کوردی")]


class GlassButton(QPushButton):
    MARGIN = 16        # room around the glass so the glow and the bigger chosen size are not clipped

    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(236 + 2 * self.MARGIN, 104 + 2 * self.MARGIN)
        self.setFocusPolicy(Qt.StrongFocus)
        self._scale = 1.0
        self._hover = False
        self._anim = QVariantAnimation(self, duration=180, easingCurve=QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._set_scale)
        self.toggled.connect(self._on_toggled)

    def _set_scale(self, v):
        self._scale = float(v)
        self.update()

    def _on_toggled(self, on: bool):
        self._anim.stop()
        self._anim.setStartValue(self._scale)
        self._anim.setEndValue(1.07 if on else 1.0)
        self._anim.start()

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(self.MARGIN, self.MARGIN, -self.MARGIN, -self.MARGIN)
        c = r.center()
        p.translate(c)
        p.scale(self._scale, self._scale)
        p.translate(-c)
        on = self.isChecked()

        if on:   # glow: wide, faint strokes around the edge
            for i in range(7):
                p.setPen(QPen(QColor(20, 184, 166, 70 - i * 9), 3 + i * 3))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(r, 22, 22)

        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        top = 95 if (self._hover or on) else 62
        g.setColorAt(0, QColor(255, 255, 255, top))
        g.setColorAt(1, QColor(255, 255, 255, 18))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(r, 22, 22)
        if on:   # teal tint inside the chosen glass
            p.setBrush(QColor(20, 184, 166, 45))
            p.drawRoundedRect(r, 22, 22)

        # light edge: brighter along the top, like a lit glass rim
        edge = QLinearGradient(r.topLeft(), r.bottomRight())
        edge.setColorAt(0, ACCENT_LIGHT if on else QColor(255, 255, 255, 150))
        edge.setColorAt(1, ACCENT if on else QColor(255, 255, 255, 40))
        p.setPen(QPen(edge, 2.2 if on else 1.3))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r.adjusted(0.6, 0.6, -0.6, -0.6), 22, 22)

        f = QFont(self.font())
        f.setPointSize(17)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#ffffff"))
        p.drawText(r, Qt.AlignCenter, self.text())

        if on:   # check mark in a small badge on the top-left corner
            b = QRectF(r.left() + 12, r.top() + 12, 24, 24)
            p.setPen(Qt.NoPen)
            p.setBrush(ACCENT)
            p.drawEllipse(b)
            path = QPainterPath(QPointF(b.left() + 6.5, b.top() + 12.5))
            path.lineTo(b.left() + 10.5, b.top() + 16.5)
            path.lineTo(b.left() + 17.5, b.top() + 8)
            p.setPen(QPen(QColor("#06201f"), 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
        if self.hasFocus() and not on:
            p.setPen(QPen(QColor(255, 255, 255, 120), 1, Qt.DashLine))
            p.drawRoundedRect(r.adjusted(5, 5, -5, -5), 18, 18)


class WelcomeDialog(QDialog):
    """Modal first-run window. After exec(): `choice` is "fa", "en" or "ckb" (None if it was closed)."""

    def __init__(self):
        super().__init__()
        self.choice: str | None = None
        self.setWindowFlag(Qt.FramelessWindowHint, True)
        self.setWindowTitle("Smart File Organizer")
        self.setLayoutDirection(Qt.LeftToRight)   # the screen is English whatever the system direction
        self.setFixedSize(900, 580)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(40, 36, 40, 44)
        lay.addStretch(2)
        logo_file = assets_dir() / "icon.png"
        if logo_file.is_file():
            logo = QLabel()
            logo.setPixmap(QPixmap(str(logo_file)).scaled(104, 104, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            logo.setAlignment(Qt.AlignCenter)
            lay.addWidget(logo)
            lay.addSpacing(18)
        title = QLabel("Welcome to Smart File Organizer")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("color:#ffffff;font-size:34px;font-weight:700;background:transparent")
        sub = QLabel("Choose your language")
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet("color:#99f6e4;font-size:19px;background:transparent")
        lay.addWidget(title)
        lay.addSpacing(6)
        lay.addWidget(sub)
        lay.addSpacing(34)

        row = QHBoxLayout()
        row.setSpacing(6)
        row.addStretch(1)
        self.buttons: dict[str, GlassButton] = {}
        for code, label in LANGUAGES:
            b = GlassButton(label)
            b.clicked.connect(lambda _=False, c=code: self.pick(c))
            self.buttons[code] = b
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addStretch(3)

        close = QPushButton("✕", self)
        close.setCursor(Qt.PointingHandCursor)
        close.setFixedSize(36, 36)
        close.move(self.width() - 46, 10)
        close.setStyleSheet("QPushButton{color:#99f6e4;background:transparent;border:none;font-size:16px}"
                            "QPushButton:hover{color:#fff;background:rgba(255,255,255,40);border-radius:18px}")
        close.clicked.connect(self.reject)

    def pick(self, code: str):
        self.choice = code
        for c, b in self.buttons.items():
            b.blockSignals(True)
            b.setChecked(c == code)
            b.blockSignals(False)
            b._on_toggled(c == code)
            b.setEnabled(False)          # no second click while the choice settles
        QTimer.singleShot(650, self.accept)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        g = QLinearGradient(0, 0, self.width(), self.height())
        g.setColorAt(0, BG_TOP)
        g.setColorAt(1, BG_BOTTOM)
        p.fillRect(self.rect(), g)
        for cx, cy, rad, a in ((self.width() * 0.82, self.height() * 0.15, 380, 60),
                               (self.width() * 0.1, self.height() * 0.95, 320, 40)):
            rg = QRadialGradient(cx, cy, rad)
            rg.setColorAt(0, QColor(20, 184, 166, a))
            rg.setColorAt(1, QColor(20, 184, 166, 0))
            p.fillRect(self.rect(), rg)
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
