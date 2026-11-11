"""Programa la reproducción MIDI local sin bloquear el hilo de Qt."""

from math import ceil
from time import monotonic_ns

import mido
from PySide6.QtCore import QObject, QTimer, Qt, Signal

from .midi import MidiEvent


class Playback(QObject):
    event = Signal(object)
    finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.timer = QTimer(self, singleShot=True, timerType=Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.advance)
        self.timeline = []
        self.position = 0
        self.started_ns = 0

    @property
    def active(self) -> bool:
        return bool(self.timeline)

    def start(self, midi: mido.MidiFile):
        if midi.type == 2 or midi.ticks_per_beat <= 0:
            raise ValueError("Usa un MIDI de tipo 0 o 1 con división por pulsos.")

        elapsed = 0.0
        timeline = []
        for message in midi:
            elapsed += message.time
            if not message.is_meta:
                timeline.append((round(elapsed * 1_000_000_000), message))
        if not timeline:
            raise ValueError("El archivo MIDI no contiene eventos para reproducir.")
        timeline.append((round(elapsed * 1_000_000_000), None))

        self.timeline = timeline
        self.position = 0
        self.started_ns = monotonic_ns()
        self.timer.start(0)

    def stop(self):
        self.timer.stop()
        self.timeline = []

    def advance(self):
        while self.position < len(self.timeline):
            timestamp_ns, message = self.timeline[self.position]
            remaining_ns = self.started_ns + timestamp_ns - monotonic_ns()
            if remaining_ns > 0:
                delay_ms = min(ceil(remaining_ns / 1_000_000), 2_147_483_647)
                self.timer.start(delay_ms)
                return
            self.position += 1
            if message is None:
                self.stop()
                self.finished.emit()
                return
            self.event.emit(MidiEvent.capture(message.copy(time=0)))
