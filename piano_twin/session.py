"""Entrega de eventos al hilo de Qt y gestión de la fuente activa."""

from dataclasses import dataclass

import mido
from PySide6.QtCore import QObject, Qt, Signal, Slot

from .demo import Demo
from .midi import MidiEvent, MidiInput, PianoState
from .playback import Playback
from .recording import Recorder


@dataclass(frozen=True, slots=True)
class RecordingCapture:
    midi: mido.MidiFile | None
    interrupted: bool
    source: str = "sin entrada"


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
        self._recording_source = "sin entrada"
        self.piano = PianoState()
        self._playback_piano = PianoState()
        self.device = None
        self.generation = 0
        self._input_event.connect(self._accept_input, Qt.ConnectionType.QueuedConnection)
        self.demo.event.connect(self._accept_event)
        self.playback.event.connect(self._accept_playback)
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
        self._recording_source = self.device or "demo"
        self.recorder = Recorder(self.piano.held)

    def finish_recording(self, *, interrupted: bool = False) -> mido.MidiFile | None:
        if self.recorder is None:
            return None
        recorder, self.recorder = self.recorder, None
        midi = recorder.finish()
        self.recording_finished.emit(midi)
        self.recording_captured.emit(RecordingCapture(midi, interrupted, self._recording_source))
        return midi

    def start_playback(self, midi, *, keep_input: bool = False):
        if not keep_input or self.device is None:
            self.stop()
        self.playback.start(midi)
        self._playback_piano.clear()
        self.keys_changed.emit({})

    def stop_playback(self):
        self.playback.stop()
        self._playback_piano.clear()
        self.keys_changed.emit(self.piano.velocities())

    @Slot()
    def _finish_playback(self):
        self.stop_playback()
        self.playback_finished.emit()

    def stop(self):
        # Una notificación en cola de un puerto anterior puede llegar tras cerrarlo.
        self.generation += 1
        self.device = None
        self.demo.stop()
        self.playback.stop()
        self._playback_piano.clear()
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
        if not self.playback.active:
            self.keys_changed.emit(self.piano.velocities())
            self.event_received.emit(event)

    @Slot(object)
    def _accept_playback(self, event: MidiEvent):
        self._playback_piano.apply(event.message)
        self.keys_changed.emit(self._playback_piano.velocities())
        self.event_received.emit(event)
