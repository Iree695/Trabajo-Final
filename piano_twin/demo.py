"""Secuencia visual de notas y acordes para probar el gemelo sin instrumento."""

from itertools import cycle

import mido
from PySide6.QtCore import QObject, QTimer, Signal

from .midi import MidiEvent


PHRASE = (
    ((48, 60), 75, 340),
    ((64,), 84, 300),
    ((67,), 96, 300),
    ((60, 64, 67), 105, 550),
    ((43, 62), 68, 340),
    ((65,), 78, 300),
    ((67,), 89, 300),
    ((55, 62, 65, 67), 100, 550),
    ((48, 60, 64), 82, 650),
    ((), 0, 450),
)


class Demo(QObject):
    event = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.advance)
        self.steps = cycle(PHRASE)
        self.held = ()

    def start(self):
        self.steps = cycle(PHRASE)
        self.advance()

    def stop(self):
        self.timer.stop()
        self.held = ()

    def advance(self):
        for note in self.held:
            self.emit_note("note_off", note, 0)
        self.held, velocity, duration = next(self.steps)
        for note in self.held:
            self.emit_note("note_on", note, velocity)
        self.timer.start(duration)

    def emit_note(self, kind, note, velocity):
        self.event.emit(MidiEvent.capture(mido.Message(kind, note=note, velocity=velocity)))
