"""Fuentes MIDI y estado del piano, independientes de la interfaz."""

from dataclasses import dataclass
from time import monotonic_ns

import mido
from mido.frozen import FrozenMessage, freeze_message


MIDI_ERRORS = (ImportError, OSError, RuntimeError, ValueError, SystemError)


@dataclass(frozen=True)
class MidiEvent:
    timestamp_ns: int
    message: FrozenMessage

    @classmethod
    def capture(cls, message: mido.Message) -> "MidiEvent":
        return cls(monotonic_ns(), freeze_message(message))


class MidiInput:
    def __init__(self):
        self.backend = mido.Backend("mido.backends.rtmidi", use_environ=False)
        self.port = None

    def names(self) -> list[str]:
        return self.backend.get_input_names()

    def open(self, name, receive):
        def callback(message):
            receive(MidiEvent.capture(message))

        self.port = self.backend.open_input(name, callback=callback)

    def close(self):
        if self.port is not None:
            port, self.port = self.port, None
            port.close()


class PianoState:
    def __init__(self):
        self.held: dict[tuple[int, int], int] = {}

    def apply(self, message: FrozenMessage):
        if message.type in ("note_on", "note_off"):
            key = (message.channel, message.note)
            if message.type == "note_on" and message.velocity:
                self.held[key] = message.velocity
            else:
                self.held.pop(key, None)
        elif message.type == "control_change" and message.control in (120, 123):
            self.held = {
                key: velocity for key, velocity in self.held.items()
                if key[0] != message.channel
            }
        elif message.type == "reset":
            self.clear()

    def velocities(self) -> dict[int, int]:
        result: dict[int, int] = {}
        for (_, note), velocity in self.held.items():
            result[note] = max(result.get(note, 0), velocity)
        return result

    def clear(self):
        self.held.clear()


NOTE_NAMES = ("Do", "Do♯", "Re", "Re♯", "Mi", "Fa",
              "Fa♯", "Sol", "Sol♯", "La", "La♯", "Si")


def note_name(note: int) -> str:
    return f"{NOTE_NAMES[note % 12]}{note // 12 - 1}"
