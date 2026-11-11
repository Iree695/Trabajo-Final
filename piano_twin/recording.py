"""Grabación de una sesión como archivo MIDI estándar de una pista."""

from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic_ns

import mido
from mido.frozen import freeze_message, thaw_message

from .midi import MidiEvent, PianoState


TICKS_PER_BEAT = 4800
TEMPO = 500_000


class Recorder:
    def __init__(self, held: dict[tuple[int, int], int]):
        self.started_ns = monotonic_ns()
        self.events: list[MidiEvent] = []
        self.piano = PianoState()
        self.sustain: set[int] = set()
        for (channel, note), velocity in held.items():
            message = mido.Message("note_on", channel=channel, note=note, velocity=velocity)
            self.capture(MidiEvent(self.started_ns, freeze_message(message)))

    def capture(self, event: MidiEvent):
        if event.timestamp_ns < self.started_ns or event.message.is_realtime:
            return
        self.events.append(event)
        message = event.message
        self.piano.apply(message)
        if message.type == "control_change":
            if message.control == 64 and message.value >= 64:
                self.sustain.add(message.channel)
            elif message.control in (64, 121):
                self.sustain.discard(message.channel)

    def finish(self) -> mido.MidiFile | None:
        if not self.events:
            return None

        end_ns = monotonic_ns()
        midi = mido.MidiFile(type=0, ticks_per_beat=TICKS_PER_BEAT)
        track = midi.add_track()
        track.append(mido.MetaMessage("set_tempo", tempo=TEMPO))
        previous_tick = 0
        for event in self.events:
            tick = max(previous_tick, self.tick_at(event.timestamp_ns))
            track.append(thaw_message(event.message).copy(time=tick - previous_tick))
            previous_tick = tick

        end_tick = max(previous_tick, self.tick_at(end_ns))
        for channel, note in self.piano.held:
            track.append(mido.Message("note_off", channel=channel, note=note,
                                      time=end_tick - previous_tick))
            previous_tick = end_tick
        for channel in sorted(self.sustain):
            track.append(mido.Message("control_change", channel=channel, control=64,
                                      value=0, time=end_tick - previous_tick))
            previous_tick = end_tick
        track.append(mido.MetaMessage("end_of_track", time=end_tick - previous_tick))
        return midi

    def tick_at(self, timestamp_ns: int) -> int:
        seconds = (timestamp_ns - self.started_ns) / 1_000_000_000
        return round(mido.second2tick(seconds, TICKS_PER_BEAT, TEMPO))


def save_recording(midi: mido.MidiFile, destination: str):
    path = Path(destination)
    with NamedTemporaryFile(dir=path.parent, suffix=".mid", delete=False) as stream:
        temporary = Path(stream.name)
    try:
        midi.save(temporary)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
