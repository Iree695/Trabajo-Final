"""Lectura de notas y posiciones musicales a partir de una sesión MIDI."""

from bisect import bisect_right
from collections import defaultdict, deque
from dataclasses import dataclass, replace
from fractions import Fraction
from math import ceil
from pathlib import Path

import mido


@dataclass(frozen=True, slots=True)
class MidiNote:
    pitch: int
    channel: int
    velocity: int
    tick: int
    start_seconds: float
    duration_seconds: float | None = None
    end_tick: int | None = None


@dataclass(frozen=True, slots=True)
class MusicalPosition:
    measure: int
    beat: float


@dataclass(frozen=True, slots=True)
class Meter:
    tick: int
    measure: int
    numerator: int
    denominator: int

    def beat_ticks(self, ticks_per_beat: int) -> Fraction:
        return Fraction(4 * ticks_per_beat, self.denominator)


@dataclass(frozen=True, slots=True)
class MidiNotes:
    notes: tuple[MidiNote, ...]
    ticks_per_beat: int
    meters: tuple[Meter, ...]
    initial_bpm: float

    def position(self, tick: int) -> MusicalPosition:
        index = bisect_right(self.meters, tick, key=lambda meter: meter.tick) - 1
        meter = self.meters[index]
        beat_ticks = meter.beat_ticks(self.ticks_per_beat)
        measures, remainder = divmod(tick - meter.tick, beat_ticks * meter.numerator)
        return MusicalPosition(meter.measure + measures, 1 + float(remainder / beat_ticks))

    def measure_start(self, measure: int) -> Fraction:
        if measure < 1:
            raise ValueError("Los compases se numeran a partir de 1.")
        index = bisect_right(self.meters, measure, key=lambda meter: meter.measure) - 1
        meter = self.meters[index]
        return meter.tick + (measure - meter.measure) * meter.numerator * meter.beat_ticks(
            self.ticks_per_beat
        )


def read_midi_notes(midi: mido.MidiFile) -> MidiNotes:
    """Conserva las pulsaciones y mide la duración hasta la liberación MIDI."""
    ticks_per_beat = midi.ticks_per_beat
    if midi.type not in (0, 1) or ticks_per_beat <= 0:
        raise ValueError("Usa un MIDI de tipo 0 o 1 con división por pulsos.")

    tick = 0
    seconds = 0.0
    tempo = initial_tempo = 500_000
    notes: list[MidiNote] = []
    active_notes: dict[tuple[int, int], deque[int]] = defaultdict(deque)
    meters = [Meter(0, 1, 4, 4)]
    for message in mido.merge_tracks(midi.tracks):
        tick += message.time
        seconds += mido.tick2second(message.time, ticks_per_beat, tempo)
        if message.type == "set_tempo":
            tempo = message.tempo
            if tempo <= 0:
                raise ValueError("El MIDI contiene un tempo inválido.")
            if tick == 0:
                initial_tempo = tempo
        elif message.type == "time_signature":
            if message.numerator <= 0:
                raise ValueError("El MIDI contiene un compás inválido.")
            previous = meters[-1]
            if (message.numerator, message.denominator) == (previous.numerator, previous.denominator):
                continue
            measure_ticks = previous.numerator * previous.beat_ticks(ticks_per_beat)
            measure = previous.measure + ceil((tick - previous.tick) / measure_ticks)
            meter = Meter(tick, measure, message.numerator, message.denominator)
            if tick == previous.tick:
                meters[-1] = meter
            else:
                meters.append(meter)
        elif message.type in ("note_on", "note_off"):
            key = (message.channel, message.note)
            if message.type == "note_on" and message.velocity > 0:
                active_notes[key].append(len(notes))
                notes.append(MidiNote(message.note, message.channel, message.velocity, tick, seconds))
            elif queue := active_notes.get(key):
                index = queue.popleft()
                note = notes[index]
                notes[index] = replace(note, duration_seconds=seconds - note.start_seconds,
                                       end_tick=tick)
                if not queue:
                    del active_notes[key]

    return MidiNotes(tuple(notes), ticks_per_beat, tuple(meters), mido.tempo2bpm(initial_tempo))


def load_reference_midi(path: Path) -> tuple[mido.MidiFile, MidiNotes]:
    midi = mido.MidiFile(path)
    score = read_midi_notes(midi)
    if not score.notes:
        raise ValueError("El archivo MIDI no contiene pulsaciones de notas.")
    return midi, score


def reference_fragment(
    score: MidiNotes, first_measure: int, last_measure: int, bpm: float,
) -> mido.MidiFile:
    """Reproduce el fragmento sobre el mismo tempo constante del análisis."""
    start = score.measure_start(first_measure)
    end = score.measure_start(last_measure + 1)
    result = mido.MidiFile(type=0, ticks_per_beat=score.ticks_per_beat)
    track = result.add_track()
    track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm)))
    events = []
    for note in score.notes:
        if start <= note.tick < end:
            onset = round(note.tick - start)
            release_tick = note.end_tick if note.end_tick is not None else note.tick + 1
            release = max(onset + 1, round(min(end, release_tick) - start))
            events.append((onset, 1, mido.Message("note_on", channel=note.channel,
                                                  note=note.pitch, velocity=note.velocity)))
            events.append((release, 0, mido.Message("note_off", channel=note.channel,
                                                    note=note.pitch)))
    previous = 0
    for tick, _, message in sorted(events, key=lambda event: event[:2]):
        track.append(message.copy(time=tick - previous))
        previous = tick
    return result
