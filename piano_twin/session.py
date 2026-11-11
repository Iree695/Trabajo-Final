"""Entrega de eventos al hilo de Qt y gestión de la fuente activa."""

from PySide6.QtCore import QObject, Qt, Signal, Slot

from .demo import Demo
from .midi import MidiEvent, MidiInput, PianoState


MIDI_ERRORS = (ImportError, OSError, RuntimeError, ValueError, SystemError)


class PianoSession(QObject):
    event_received = Signal(object)
    keys_changed = Signal(object)
    _input_event = Signal(int, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.input = MidiInput()
        self.demo = Demo(self)
        self.piano = PianoState()
        self.device = None
        self.generation = 0
        self._input_event.connect(self._accept_input, Qt.ConnectionType.QueuedConnection)
        self.demo.event.connect(self._accept_event)

    def connect_device(self, name: str):
        self.stop()
        generation = self.generation
        self.input.open(name, lambda event: self._input_event.emit(generation, event))
        self.device = name

    def start_demo(self):
        self.stop()
        self.demo.start()

    def stop(self):
        # Una notificación en cola de un puerto anterior puede llegar tras cerrarlo.
        self.generation += 1
        self.device = None
        self.demo.stop()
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
        self.piano.apply(event.message)
        self.keys_changed.emit(self.piano.velocities())
        self.event_received.emit(event)
