"""Entrega de eventos al hilo de Qt y gestión de la fuente activa."""

from dataclasses import dataclass

import mido
from PySide6.QtCore import QObject, Qt, Signal, Slot

from .demo import Demo
from .midi import MidiEvent, MidiInput, PianoState
from .playback import Playback
from .recording import Recorder


MIDI_ERRORS = (ImportError, OSError, RuntimeError, ValueError, SystemError)


@dataclass(frozen=True, slots=True)
class RecordingCapture:
    midi: mido.MidiFile | None
    interrupted: bool


class PianoSession(QObject):
    event_received = Signal(object)
    keys_changed = Signal(object)
    recording_finished = Signal(object)
    recording_captured = Signal(object)
    playback_finished = Signal()
    _input_event = Signal(int, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.input = MidiInput()
        self.demo = Demo(self)
        self.playback = Playback(self)
        self.recorder = None
        self.piano = PianoState()
        self.device = None
        self.generation = 0
        self._input_event.connect(self._accept_input, Qt.ConnectionType.QueuedConnection)
        self.demo.event.connect(self._accept_event)
        self.playback.event.connect(self._accept_event)
        self.playback.finished.connect(self._finish_playback)

    def connect_device(self, name: str):
        self.stop()
        generation = self.generation
        self.input.open(name, lambda event: self._input_event.emit(generation, event))
        self.device = name

    def start_demo(self):
        self.stop()
        self.demo.start()

    def start_recording(self):
        self.recorder = Recorder(self.piano.held)

    def finish_recording(self, *, interrupted: bool = False):
        if self.recorder is not None:
            recorder, self.recorder = self.recorder, None
            midi = recorder.finish()
            self.recording_finished.emit(midi)
            self.recording_captured.emit(RecordingCapture(midi, interrupted))

    def start_playback(self, midi):
        self.stop()
        self.playback.start(midi)

    @Slot()
    def _finish_playback(self):
        self.stop()
        self.playback_finished.emit()

    def stop(self):
        # Una notificación en cola de un puerto anterior puede llegar tras cerrarlo.
        self.generation += 1
        self.device = None
        self.demo.stop()
        self.playback.stop()
        self.finish_recording(interrupted=True)
        try:
            self.input.close()
        finally:
            self.piano.clear()
            self.keys_changed.emit({})

    @Slot(int, object)
    def _accept_input(self, generation: int, event: MidiEvent):
        if self.device is not None and generation == self.generation:
            self._accept_event(event)

    @Slot(object)
    def _accept_event(self, event: MidiEvent):
        if self.recorder is not None:
            self.recorder.capture(event)
        self.piano.apply(event.message)
        self.keys_changed.emit(self.piano.velocities())
        self.event_received.emit(event)
