"""Maqueta de un teclado musical dibujada con Qt."""

import json
from pathlib import Path
from time import monotonic

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Slot
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .midi import note_name


YAMAHA_MODEL = json.loads(
    (Path(__file__).with_name("assets") / "psr_e343.json").read_text(encoding="utf-8")
)
YAMAHA_RANGE = (YAMAHA_MODEL["keyboard"]["first_note"], YAMAHA_MODEL["keyboard"]["last_note"])
FULL_RANGE = (21, 108)
RELEASE_SECONDS = 0.18


class PianoKeyboard(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(130)
        self.active = {}
        self.releasing = {}
        self.animation = QTimer(self, interval=16)
        self.animation.timeout.connect(self.animate)
        self.set_note_range(*YAMAHA_RANGE)

    def set_note_range(self, first: int, last: int):
        self.white_notes = tuple(
            note for note in range(first, last + 1) if note % 12 not in (1, 3, 6, 8, 10)
        )
        self.setAccessibleName(f"Teclado virtual de {last - first + 1} teclas")
        self.update()

    def sizeHint(self):
        return QSize(960, 230)

    @Slot(object)
    def set_velocities(self, velocities: dict[int, int]):
        now = monotonic()
        for note in self.active.keys() - velocities.keys():
            self.releasing[note] = (self.active[note], now)
        for note in velocities:
            self.releasing.pop(note, None)
        self.active = velocities
        if self.releasing and not self.animation.isActive():
            self.animation.start()
        self.update()

    def animate(self):
        now = monotonic()
        self.releasing = {
            note: (velocity, start)
            for note, (velocity, start) in self.releasing.items()
            if now - start < RELEASE_SECONDS
        }
        self.update()
        if not self.releasing:
            self.animation.stop()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        now = monotonic()
        width = self.width() / len(self.white_notes)
        height = self.height() - 1

        for index, note in enumerate(self.white_notes):
            rect = QRectF(index * width + 0.5, 0.5, width - 1, height)
            self.draw_key(painter, rect, note, False, now)
            if note % 12 == 0:
                painter.setPen(QColor("#213746"))
                painter.drawText(rect.adjusted(0, 0, 0, -7),
                                 Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
                                 str(note // 12 - 1))

        for index, note in enumerate(self.white_notes[:-1]):
            if self.white_notes[index + 1] - note == 2:
                rect = QRectF((index + 1) * width - width * 0.31, 0.5,
                              width * 0.62, height * 0.61)
                self.draw_key(painter, rect, note + 1, True, now)

    def draw_key(self, painter, rect, note, black, now):
        base = QColor("#192532" if black else "#edf3f7")
        accent = QColor("#40e5b1")
        strength = 0.0
        if note in self.active:
            strength = 0.60 + 0.40 * self.active[note] / 127
        elif note in self.releasing:
            velocity, start = self.releasing[note]
            strength = (0.60 + 0.40 * velocity / 127) * max(0.0, 1 - (now - start) / RELEASE_SECONDS)
        fill = QColor.fromRgbF(
            base.redF() + strength * (accent.redF() - base.redF()),
            base.greenF() + strength * (accent.greenF() - base.greenF()),
            base.blueF() + strength * (accent.blueF() - base.blueF()),
        )
        painter.setPen(QPen(QColor("#101a23"), 1))
        painter.setBrush(fill)
        painter.drawRoundedRect(rect, 2, 2)
