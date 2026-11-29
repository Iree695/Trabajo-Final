"""Secuencia de notas y acordes con sonido local para probar el gemelo."""

import wave
from array import array
from itertools import cycle
from math import exp, sin, tau
from pathlib import Path
from sys import byteorder
from tempfile import TemporaryDirectory

import mido
from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtMultimedia import QMediaDevices, QSoundEffect

from .midi import MidiEvent


SAMPLE_RATE = 22_050
PHRASE = (
    ((48, 60), 75, 340),
    ((64,), 84, 300),
    ((67,), 96, 300),
    ((60, 64, 67), 105, 550),
    ((43, 61), 68, 340),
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
        self.timer = QTimer(self, singleShot=True, timerType=Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.advance)
        self.steps = cycle(enumerate(PHRASE))
        self.held = ()
        self._sound_dir = None
        self._sound = None
        self._starting = False

    def start(self):
        self.steps = cycle(enumerate(PHRASE))
        if self._sound is None and not QMediaDevices.defaultAudioOutput().isNull():
            self._prepare_audio()
        self._starting = True
        self._start_when_ready()

    def stop(self):
        self._starting = False
        self.timer.stop()
        if self._sound is not None:
            self._sound.stop()
        self.held = ()

    def _prepare_audio(self):
        try:
            self._sound_dir = TemporaryDirectory(prefix="gemelo-demo-")
            path = Path(self._sound_dir.name) / "demo.wav"
            _write_phrase(path)
        except OSError:
            return
        self._sound = QSoundEffect(self)
        self._sound.statusChanged.connect(self._start_when_ready)
        self._sound.setSource(QUrl.fromLocalFile(str(path)))

    def _start_when_ready(self):
        if not self._starting:
            return
        if self._sound is not None and self._sound.status() == QSoundEffect.Status.Loading:
            return
        self._starting = False
        self.advance()

    def advance(self):
        for note in self.held:
            self.emit_note("note_off", note, 0)
        step, (self.held, velocity, duration) = next(self.steps)
        if step == 0 and self._sound is not None and self._sound.status() == QSoundEffect.Status.Ready:
            self._sound.stop()
            self._sound.play()
        for note in self.held:
            self.emit_note("note_on", note, velocity)
        self.timer.start(duration)

    def emit_note(self, kind, note, velocity):
        self.event.emit(MidiEvent.capture(mido.Message(kind, note=note, velocity=velocity)))


def _write_phrase(path: Path):
    samples = array("h")
    for notes, velocity, duration in PHRASE:
        frames = round(SAMPLE_RATE * duration / 1000)
        if not notes:
            samples.extend([0] * frames)
            continue
        steps = [tau * 440 * 2 ** ((note - 69) / 12) / SAMPLE_RATE for note in notes]
        amplitude = 13_000 * velocity / (127 * len(notes))
        for frame in range(frames):
            seconds = frame / SAMPLE_RATE
            envelope = min(1.0, seconds / 0.006, (frames - frame - 1) / (0.035 * SAMPLE_RATE))
            tone = sum(sin(step * frame) + 0.28 * sin(2 * step * frame) for step in steps)
            samples.append(round(amplitude * envelope * exp(-3.5 * seconds) * tone))
    if byteorder != "little":
        samples.byteswap()
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(SAMPLE_RATE)
        audio.writeframes(samples.tobytes())
