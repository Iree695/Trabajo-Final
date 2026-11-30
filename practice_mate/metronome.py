"""Metrónomo de PracticeMate con clic audible y pulsos para la interfaz."""

import wave
from array import array
from math import ceil, isfinite, pi, sin
from pathlib import Path
from sys import byteorder
from tempfile import TemporaryDirectory
from time import monotonic_ns

from PySide6.QtCore import QObject, QTimer, Qt, QUrl, Signal
from PySide6.QtMultimedia import QSoundEffect


class Metronome(QObject):
    beat = Signal(int)
    audio_unavailable = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._timer = QTimer(self, singleShot=True, timerType=Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._tick)
        self._period_ns = 0
        self._origin_ns: int | None = None
        self._next_beat = 0
        self._sound_dir = TemporaryDirectory(prefix="practicemate-click-")
        sound_path = Path(self._sound_dir.name) / "pulso.wav"
        _write_click(sound_path)
        self._sound = QSoundEffect(self)
        self._sound.statusChanged.connect(self._start_clock)
        self._sound.setSource(QUrl.fromLocalFile(str(sound_path)))

    @property
    def active(self) -> bool:
        return self._period_ns > 0

    def start(self, bpm: float):
        if not isfinite(bpm) or not 1 <= bpm <= 600:
            raise ValueError("El metrónomo admite un tempo entre 1 y 600 BPM.")
        self.stop()
        self._period_ns = round(60_000_000_000 / bpm)
        self._start_clock()

    def stop(self):
        self._period_ns = 0
        self._origin_ns = None
        self._next_beat = 0
        self._timer.stop()
        self._sound.stop()

    def _start_clock(self):
        status = self._sound.status()
        if not self.active or self._origin_ns is not None or status == QSoundEffect.Status.Loading:
            return
        self._origin_ns = monotonic_ns()
        self._timer.start(0)
        if status != QSoundEffect.Status.Ready:
            self.audio_unavailable.emit()

    def _tick(self):
        if self._origin_ns is None:
            return
        elapsed = monotonic_ns() - self._origin_ns
        current_beat = elapsed // self._period_ns
        if current_beat < self._next_beat:
            self._schedule()
            return
        # Si la interfaz se retrasa, continúa en el pulso del reloj sin agrupar clics.
        self._next_beat = current_beat + 1
        self._schedule()
        if self._sound.status() == QSoundEffect.Status.Ready:
            self._sound.play()
        self.beat.emit(current_beat + 1)

    def _schedule(self):
        due_ns = self._origin_ns + self._next_beat * self._period_ns
        self._timer.start(max(0, ceil((due_ns - monotonic_ns()) / 1_000_000)))


def _write_click(path: Path):
    sample_rate = 44_100
    samples_per_click = round(sample_rate * 0.030)
    samples = array("h", (
        round(10_000 * (1 - index / samples_per_click)
              * sin(2 * pi * 1_200 * index / sample_rate))
        for index in range(samples_per_click)
    ))
    if byteorder != "little":
        samples.byteswap()
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(sample_rate)
        audio.writeframes(samples.tobytes())
