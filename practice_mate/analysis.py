"""Compara una toma MIDI con un fragmento a un tempo objetivo constante."""

from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from fractions import Fraction
from itertools import groupby
from math import ceil, isfinite
from statistics import median
from typing import Literal

from piano_twin.midi_notes import MidiNote, MidiNotes, MusicalPosition


CHORD_WINDOW_SECONDS = 0.035
MIN_MATCH_FRACTION = 0.70
MAX_ALIGNMENT_CELLS = 2_000_000


@dataclass(frozen=True, slots=True)
class NoteIssue:
    kind: Literal["missing", "extra", "early", "late"]
    position: MusicalPosition
    pitch: int
    reference_index: int | None
    deviation_ms: float | None = None


@dataclass(frozen=True, slots=True)
class MeasureTempo:
    measure: int
    bpm: float
    intervals: int


@dataclass(frozen=True, slots=True)
class AnalysisResult:
    reference_notes: int
    recorded_notes: int
    matched_notes: int
    target_bpm: float
    issues: tuple[NoteIssue, ...] = ()
    tempos: tuple[MeasureTempo, ...] = ()
    unreliable_reason: str | None = None

    @property
    def reliable(self) -> bool:
        return self.unreliable_reason is None


@dataclass(frozen=True, slots=True)
class _Onset:
    notes: tuple[tuple[int, MidiNote], ...]
    time: float
    pitches: Counter[int]


def _performance_onsets(notes: tuple[MidiNote, ...]) -> list[_Onset]:
    groups: list[list[tuple[int, MidiNote]]] = []
    for index, note in enumerate(notes):
        if groups:
            first = groups[-1][0][1]
            close = note.start_seconds - first.start_seconds <= CHORD_WINDOW_SECONDS
            same_pitch = any(n.pitch == note.pitch for _, n in groups[-1])
            if close and (not same_pitch or note.start_seconds == first.start_seconds):
                groups[-1].append((index, note))
                continue
        groups.append([(index, note)])
    return [
        _Onset(tuple(group), group[0][1].start_seconds, Counter(note.pitch for _, note in group))
        for group in groups
    ]


def _align(reference: list[_Onset], recorded: list[_Onset]) -> list[tuple[_Onset, _Onset]]:
    """Maximiza coincidencias en orden y usa el tiempo para resolver empates."""
    columns = len(recorded) + 1
    if (len(reference) + 1) * columns > MAX_ALIGNMENT_CELLS:
        raise ValueError("Selecciona un fragmento más corto para compararlo.")

    directions = bytearray((len(reference) + 1) * columns)
    previous = [(0, 0.0)] * columns
    initial_offset = recorded[0].time - reference[0].time
    for row, expected in enumerate(reference, 1):
        current = [(0, 0.0)]
        for column, actual in enumerate(recorded, 1):
            best, direction = previous[column], 1
            if current[-1] > best:
                best, direction = current[-1], 2
            overlap = sum(min(count, actual.pitches[pitch])
                          for pitch, count in expected.pitches.items())
            if overlap:
                count, score = previous[column - 1]
                distance = abs(actual.time - expected.time - initial_offset)
                matched = (count + overlap, score - distance)
                if matched >= best:
                    best, direction = matched, 3
            current.append(best)
            directions[row * columns + column] = direction
        previous = current

    row, column = len(reference), len(recorded)
    matches = []
    while row and column:
        direction = directions[row * columns + column]
        if direction == 3:
            matches.append((reference[row - 1], recorded[column - 1]))
        if direction != 2:
            row -= 1
        if direction != 1:
            column -= 1
    return matches[::-1]


def _matched_notes(
    onsets: list[tuple[_Onset, _Onset]],
) -> dict[int, tuple[int, MidiNote]]:
    matches = {}
    for expected, actual in onsets:
        by_pitch = defaultdict(deque)
        for index, note in actual.notes:
            by_pitch[note.pitch].append((index, note))
        for index, note in expected.notes:
            candidates = by_pitch.get(note.pitch)
            if candidates:
                matches[index] = candidates.popleft()
    return matches


def _measure_tempos(
    reference: MidiNotes, aligned: list[tuple[_Onset, _Onset]]
) -> tuple[MeasureTempo, ...]:
    intervals_by_measure: dict[int, list[float]] = defaultdict(list)
    for (before, played_before), (after, played_after) in zip(aligned, aligned[1:]):
        start_tick = before.notes[0][1].tick
        end_tick = after.notes[0][1].tick
        measure = reference.position(start_tick).measure
        elapsed = played_after.time - played_before.time
        if elapsed > 0 and reference.position(end_tick).measure == measure:
            quarters = (end_tick - start_tick) / reference.ticks_per_beat
            intervals_by_measure[measure].append(60 * quarters / elapsed)

    return tuple(
        MeasureTempo(measure, median(intervals), len(intervals))
        for measure, intervals in sorted(intervals_by_measure.items())
        if len(intervals) >= 2
    )


def compare_performance(
    reference: MidiNotes,
    recorded: MidiNotes,
    *,
    first_measure: int = 1,
    last_measure: int | None = None,
    target_bpm: float | None = None,
    tolerance_ms: float = 100.0,
    start_offset_seconds: float | None = None,
) -> AnalysisResult:
    """Localiza omisiones, extras y desviaciones respecto al pulso esperado."""
    if not reference.notes:
        raise ValueError("La referencia no contiene notas.")
    if last_measure is None:
        last_measure = reference.position(reference.notes[-1].tick).measure
    if last_measure < first_measure:
        raise ValueError("El último compás debe ser igual o posterior al primero.")
    bpm = reference.initial_bpm if target_bpm is None else target_bpm
    if not isfinite(bpm) or bpm <= 0 or not isfinite(tolerance_ms) or tolerance_ms <= 0:
        raise ValueError("El tempo objetivo y la tolerancia deben ser positivos.")
    if start_offset_seconds is not None and not isfinite(start_offset_seconds):
        raise ValueError("El inicio del ejercicio debe ser un instante válido.")

    start_tick = reference.measure_start(first_measure)
    end_tick = reference.measure_start(last_measure + 1)
    expected_notes = [
        (index, note) for index, note in enumerate(reference.notes)
        if start_tick <= note.tick < end_tick
    ]
    if not expected_notes:
        raise ValueError("El fragmento seleccionado no contiene notas.")
    if not recorded.notes:
        return AnalysisResult(len(expected_notes), 0, 0, bpm,
                              unreliable_reason="No se registraron notas en el intento.")

    seconds_per_tick = 60 / (bpm * reference.ticks_per_beat)
    expected_onsets = []
    for tick, items in groupby(expected_notes, key=lambda item: item[1].tick):
        chord = tuple(items)
        expected_onsets.append(_Onset(
            chord, float(tick - start_tick) * seconds_per_tick,
            Counter(note.pitch for _, note in chord),
        ))
    aligned = _align(expected_onsets, _performance_onsets(recorded.notes))
    matches = _matched_notes(aligned)
    midpoint = (expected_notes[0][1].tick + expected_notes[-1][1].tick) / 2
    matched_ticks = [reference.notes[index].tick for index in matches]
    enough_matches = len(matches) >= MIN_MATCH_FRACTION * max(
        len(expected_notes), len(recorded.notes)
    )
    covers_passage = bool(matched_ticks) and min(matched_ticks) <= midpoint <= max(matched_ticks)
    if not enough_matches or not covers_passage:
        return AnalysisResult(
            len(expected_notes), len(recorded.notes), len(matches), bpm,
            unreliable_reason="No se ha podido identificar bien el fragmento.",
        )

    offset = start_offset_seconds
    if offset is None:
        offset = median(actual.time - expected.time for expected, actual in aligned[:3])

    issues = _note_issues(
        reference, expected_notes, recorded, matches, start_tick, end_tick,
        seconds_per_tick, offset, tolerance_ms,
    )
    return AnalysisResult(
        len(expected_notes), len(recorded.notes), len(matches), bpm,
        issues, _measure_tempos(reference, aligned),
    )


def _note_issues(
    reference: MidiNotes,
    expected: list[tuple[int, MidiNote]],
    recorded: MidiNotes,
    matches: dict[int, tuple[int, MidiNote]],
    start_tick: Fraction,
    end_tick: Fraction,
    seconds_per_tick: float,
    offset: float,
    tolerance_ms: float,
) -> tuple[NoteIssue, ...]:
    issues = []
    for index, note in expected:
        position = reference.position(note.tick)
        if index not in matches:
            issues.append(NoteIssue("missing", position, note.pitch, index))
            continue
        _, played = matches[index]
        expected_time = offset + float(note.tick - start_tick) * seconds_per_tick
        deviation = 1000 * (played.start_seconds - expected_time)
        if abs(deviation) > tolerance_ms:
            kind = "late" if deviation > 0 else "early"
            issues.append(NoteIssue(kind, position, note.pitch, index, deviation))

    matched_inputs = {index for index, _ in matches.values()}
    for index, note in enumerate(recorded.notes):
        if index not in matched_inputs:
            estimated_tick = round(start_tick + (note.start_seconds - offset) / seconds_per_tick)
            tick = max(ceil(start_tick), min(estimated_tick, ceil(end_tick) - 1))
            issues.append(NoteIssue("extra", reference.position(tick), note.pitch, None))
    return tuple(sorted(issues, key=lambda issue: (issue.position.measure, issue.position.beat)))
