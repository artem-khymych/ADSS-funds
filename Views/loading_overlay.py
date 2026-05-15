

from __future__ import annotations
import math
from PyQt5.QtWidgets import QWidget, QLabel, QVBoxLayout
from PyQt5.QtCore import Qt, QTimer, QRect, QThread, pyqtSignal, QObject
from PyQt5.QtGui import QPainter, QColor, QPen, QFont, QLinearGradient



class TuningWorker(QObject):
    progress  = pyqtSignal(int, int, str)
    finished  = pyqtSignal(object)
    error     = pyqtSignal(str)

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self._fn     = fn
        self._args   = args
        self._kwargs = kwargs

    def run(self):
        try:
            result = self._fn(*self._args, **self._kwargs)
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


# ─── Спінер ──────────────────────────────────────────────────────────────────

class SpinnerWidget(QWidget):

    def __init__(self, parent=None, size: int = 56):
        super().__init__(parent)
        self._size  = size
        self._angle = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WA_TranslucentBackground)

    def start(self):
        self._timer.start(18)

    def stop(self):
        self._timer.stop()

    def _tick(self):
        self._angle = (self._angle + 6) % 360
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = self._size
        pen_w = max(4, s // 10)
        rect  = QRect(pen_w, pen_w, s - 2 * pen_w, s - 2 * pen_w)

        # Сіре тло кільця
        bg_pen = QPen(QColor(60, 70, 90, 120))
        bg_pen.setWidth(pen_w)
        bg_pen.setCapStyle(Qt.RoundCap)
        p.setPen(bg_pen)
        p.drawArc(rect, 0, 360 * 16)

        # Градієнтна дуга
        hue = int(self._angle * 360 / 360) % 360
        color = QColor.fromHsv(200 + hue % 60, 220, 255)
        arc_pen = QPen(color)
        arc_pen.setWidth(pen_w)
        arc_pen.setCapStyle(Qt.RoundCap)
        p.setPen(arc_pen)
        p.drawArc(rect, -self._angle * 16, 100 * 16)
        p.end()


# ─── Оверлей ─────────────────────────────────────────────────────────────────

class LoadingOverlay(QWidget):


    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.hide()

        card = QWidget(self)
        card.setFixedWidth(340)
        card.setStyleSheet("""
            QWidget {
                background: rgba(15, 20, 35, 230);
                border-radius: 16px;
                border: 1px solid rgba(100, 160, 255, 80);
            }
        """)

        vbox = QVBoxLayout(card)
        vbox.setContentsMargins(32, 28, 32, 28)
        vbox.setSpacing(12)
        vbox.setAlignment(Qt.AlignCenter)

        self._spinner = SpinnerWidget(card, size=64)
        vbox.addWidget(self._spinner, 0, Qt.AlignCenter)

        self._title = QLabel("Підбір гіперпараметрів")
        self._title.setAlignment(Qt.AlignCenter)
        self._title.setStyleSheet(
            "color: #c8d8f0; font-size: 15px; font-weight: bold;"
            "background: transparent; border: none;"
        )
        self._title.setFont(QFont("Arial", 11, QFont.Bold))
        vbox.addWidget(self._title)

        self._msg = QLabel("Ініціалізація…")
        self._msg.setAlignment(Qt.AlignCenter)
        self._msg.setWordWrap(True)
        self._msg.setStyleSheet(
            "color: #7090b8; font-size: 12px; background: transparent; border: none;"
        )
        vbox.addWidget(self._msg)

        self._prog_label = QLabel("")
        self._prog_label.setAlignment(Qt.AlignCenter)
        self._prog_label.setStyleSheet(
            "color: #4a9edf; font-size: 11px; font-weight: bold;"
            "background: transparent; border: none;"
        )
        vbox.addWidget(self._prog_label)

        # Dots animation
        self._dots_timer = QTimer(self)
        self._dots_timer.timeout.connect(self._animate_dots)
        self._dots_state = 0

        self._card = card
        self._position_card()

    # ── public ───────────────────────────────────────────────────────────────

    def show_overlay(self, title: str = "Підбір гіперпараметрів"):
        self._title.setText(title)
        self._msg.setText("Ініціалізація…")
        self._prog_label.setText("")
        self.resize(self.parent().size())
        self._position_card()
        self.show()
        self.raise_()
        self._spinner.start()
        self._dots_timer.start(400)

    def hide_overlay(self):
        self._spinner.stop()
        self._dots_timer.stop()
        self.hide()

    def set_message(self, msg: str):
        self._msg.setText(msg)

    def set_progress(self, step: int, total: int):
        if total > 0:
            pct = int(step / total * 100)
            self._prog_label.setText(f"{step} / {total}   •   {pct}%")

    # ── internal ─────────────────────────────────────────────────────────────

    def _animate_dots(self):
        dots = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
        self._dots_state = (self._dots_state + 1) % len(dots)
        text = self._msg.text().rstrip(" ⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏")
        self._msg.setText(f"{text} {dots[self._dots_state]}")

    def _position_card(self):
        p = self.parent()
        if p:
            cx = (p.width()  - self._card.sizeHint().width())  // 2
            cy = (p.height() - self._card.sizeHint().height()) // 2
            self._card.move(max(0, cx), max(0, cy))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.resize(self.parent().size() if self.parent() else self.size())
        self._position_card()

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(5, 10, 20, 170))
        p.end()