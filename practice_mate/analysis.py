"""Compara una toma MIDI con un fragmento a un tempo objetivo constante."""

from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from fractions import Fraction
from itertools import groupby
from math import ceil, isfinite
from statistics import median
from typing import Literal

from piano_twin.midi_notes import MidiNote, MidiNotes, MusicalPosition


CHORD_WINDOW_SECONDS = 0.035
CHORD_NOTE_SPREAD_SECONDS = 0.080
MIN_MATCH_FRACTION = 0.70
MIN_PARTIAL_TAKE_FRACTION = 0.40
MIN_PARTIAL_MATCHED_NOTES = 12
MIN_PARTIAL_SPAN = 0.60
MIN_DIAGNOSTIC_PART_FRACTION = 0.65
MIN_DIAGNOSTIC_TAKE_FRACTION = 0.45
MIN_DIAGNOSTIC_SPAN = 0.75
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
    bpm: float | None
    intervals: int
    approximate: bool = False


@dataclass(frozen=True, slots=True)
class AnalysisResult:
    reference_notes: int
    recorded_notes: int
    matched_notes: int
    target_bpm: float
    issues: tuple[NoteIssue, ...] = ()
    tempos: tuple[MeasureTempo, ...] = ()
    unreliable_reason: str | None = None
    partial_scope: tuple[int, ...] = ()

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


def _align(reference: list[_Onset], recorded: list[_Onset], *, start_offset_seconds=None) -> list[tuple[_Onset, _Onset]]:
    """Maximiza coincidencias en orden y usa el tiempo para resolver empates."""
    columns = len(recorded) + 1
    if (len(reference) + 1) * columns > MAX_ALIGNMENT_CELLS:
        raise ValueError("Selecciona un fragmento más corto para compararlo.")

    directions = bytearray((len(reference) + 1) * columns)
    previous = [(0, 0.0)] * columns
    initial_offset = (recorded[0].time - reference[0].time if start_offset_seconds is None else start_offset_seconds)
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
    performance: list[_Onset],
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
    _recover_chord_notes(onsets, performance, matches)
    return matches


def _recover_chord_notes(onsets, performance, matches):
    """Recupera notas del acorde que quedaron fuera del grupo de entrada inicial."""
    if not any(len(expected.pitches) > 1 for expected, _ in onsets):
        return

    used = {played_index for played_index, _ in matches.values()}
    available = defaultdict(list)
    for played in performance:
        for index, note in played.notes:
            if index not in used:
                available[note.pitch].append((index, note))
    if not available:
        return

    for row, (expected, played) in enumerate(onsets):
        if len(expected.pitches) < 2:
            continue
        earliest = played.time - CHORD_NOTE_SPREAD_SECONDS
        latest = played.time + CHORD_NOTE_SPREAD_SECONDS
        if row:
            earliest = max(earliest, (onsets[row - 1][1].time + played.time) / 2)
        if row + 1 < len(onsets):
            latest = min(latest, (onsets[row + 1][1].time + played.time) / 2)

        present = {note.pitch for index, note in expected.notes if index in matches}
        for index, note in expected.notes:
            candidates = available.get(note.pitch)
            if note.pitch in present or not candidates:
                continue
            start = bisect_left(candidates, earliest, key=lambda item: item[1].start_seconds)
            end = bisect_right(candidates, latest, key=lambda item: item[1].start_seconds)
            closest = min((item for item in candidates[start:end] if item[0] not in used),
                          key=lambda item: abs(item[1].start_seconds - played.time), default=None)
            if closest is not None:
                matches[index] = closest
                used.add(closest[0])
                present.add(note.pitch)


def _reference_onsets(notes, start_tick, seconds_per_tick):
    onsets = []
    for tick, items in groupby(notes, key=lambda item: item[1].tick):
        chord = tuple(items)
        onsets.append(_Onset(chord, float(tick - start_tick) * seconds_per_tick,
                            Counter(note.pitch for _, note in chord)))
    return onsets


def _reliable_match(expected, aligned, count, recorded_count, *, take_fraction=MIN_MATCH_FRACTION):
    minimum = max(MIN_MATCH_FRACTION * len(expected), take_fraction * recorded_count)
    if not aligned or count < minimum:
        return False
    first, last = _matched_tick_range(aligned)
    midpoint = (expected[0][1].tick + expected[-1][1].tick) / 2
    return first <= midpoint <= last


def _matched_tick_range(aligned):
    return aligned[0][0].notes[0][1].tick, aligned[-1][0].notes[0][1].tick


def _partial_evidence(aligned, matches):
    return len(aligned) >= 3 and len({note.pitch for _, note in matches.values()}) >= 2


def _partial_take_fraction(count, aligned):
    if count >= MIN_PARTIAL_MATCHED_NOTES and len(aligned) >= 4:
        return MIN_PARTIAL_TAKE_FRACTION
    return MIN_MATCH_FRACTION


def _supports_diagnostic(part, aligned, matches, recorded_count):
    count = len(matches)
    if (count < max(8, MIN_DIAGNOSTIC_PART_FRACTION * len(part),
                    MIN_DIAGNOSTIC_TAKE_FRACTION * recorded_count)
            or len({note.pitch for _, note in matches.values()}) < 4):
        return False
    first, last = _matched_tick_range(aligned)
    return last - first >= MIN_DIAGNOSTIC_SPAN * (part[-1][1].tick - part[0][1].tick)


def _combine_supported_parts(candidates):
    parts = []
    used = set()
    for part, aligned, matches in sorted(candidates, key=lambda item: len(item[2]), reverse=True):
        if not _reliable_match(part, aligned, len(matches), len(part)):
            continue
        played = {index for index, _ in matches.values()}
        if len(played - used) >= MIN_MATCH_FRACTION * len(part):
            parts.append(part)
            used.update(played)
    if len(parts) < 2:
        return []
    return sorted(entry for part in parts for entry in part)


def _recognize_part(expected, actual, aligned, matches, recorded_count, start_tick, seconds_per_tick,
                    *, infer_from_matches, start_offset_seconds):
    channels = defaultdict(list)
    for index, note in expected:
        channels[note.channel].append((index, note))

    best = None
    best_count = 0
    diagnostic = None
    diagnostic_count = 0
    candidates = []
    if len(channels) > 1:
        for part in channels.values():
            if len(part) < 3:
                continue
            part_alignment = _align(_reference_onsets(part, start_tick, seconds_per_tick), actual,
                                    start_offset_seconds=start_offset_seconds)
            part_matches = _matched_notes(part_alignment, actual)
            if _partial_evidence(part_alignment, part_matches):
                candidates.append((part, part_alignment, part_matches))

    combined = _combine_supported_parts(candidates)
    if combined and len(combined) < len(expected):
        combined_alignment = _align(_reference_onsets(combined, start_tick, seconds_per_tick), actual,
                                    start_offset_seconds=start_offset_seconds)
        candidates.append((combined, combined_alignment, _matched_notes(combined_alignment, actual)))

    for candidate in candidates:
        part, part_alignment, part_matches = candidate
        count = len(part_matches)
        fraction = _partial_take_fraction(count, part_alignment) if infer_from_matches else MIN_MATCH_FRACTION
        if count > best_count and _reliable_match(part, part_alignment, count, recorded_count, take_fraction=fraction):
            best, best_count = candidate, count
        elif (infer_from_matches and count > diagnostic_count
              and _supports_diagnostic(part, part_alignment, part_matches, recorded_count)):
            diagnostic, diagnostic_count = candidate, count

    # Una parte identificada permite conservar también sus notas que faltan.
    if best is not None or not infer_from_matches:
        return best, diagnostic
    is_polyphonic = len(channels) > 1 or any(len(onset.notes) > 1 for onset, _ in aligned)
    pitch_count = len({note.pitch for _, note in matches.values()})
    fraction = _partial_take_fraction(len(matches), aligned)
    if is_polyphonic and len(matches) >= fraction * recorded_count and len(aligned) >= 3 and pitch_count >= 3:
        first, last = _matched_tick_range(aligned)
        span = expected[-1][1].tick - expected[0][1].tick
        if last - first >= MIN_PARTIAL_SPAN * span:
            # Sin una pista identificable solo podemos evaluar las notas alineadas y las extras.
            played_part = [entry for entry in expected if entry[0] in matches]
            return (played_part, aligned, matches), diagnostic
    return best, diagnostic


def _measure_tempos(
    reference: MidiNotes, recorded: list[_Onset], aligned: list[tuple[_Onset, _Onset]],
    *, start_tick: Fraction, end_tick: Fraction, seconds_per_tick: float,
) -> tuple[MeasureTempo, ...]:
    # Las notas emparejadas sitúan las demás pulsaciones dentro de la partitura.
    ticks = [expected.notes[0][1].tick for expected, _ in aligned]
    times = [played.time for _, played in aligned]
    played_measures = set()
    for onset in recorded:
        following = bisect_right(times, onset.time)
        if 0 < following < len(times):
            elapsed = times[following] - times[following - 1]
            fraction = (onset.time - times[following - 1]) / elapsed
            tick = ticks[following - 1] + fraction * (ticks[following] - ticks[following - 1])
        else:
            anchor = 0 if following == 0 else -1
            tick = ticks[anchor] + (onset.time - times[anchor]) / seconds_per_tick
        tick = round(tick)
        if start_tick <= tick < end_tick:
            played_measures.add(reference.position(tick).measure)

    measures = sorted(played_measures)
    intervals_by_measure: dict[int, list[float]] = defaultdict(list)
    boundary_intervals: dict[int, list[float]] = defaultdict(list)
    for (before, played_before), (after, played_after) in zip(aligned, aligned[1:]):
        first_tick = before.notes[0][1].tick
        last_tick = after.notes[0][1].tick
        first_measure = reference.position(first_tick).measure
        last_measure = reference.position(last_tick).measure
        elapsed = played_after.time - played_before.time
        if elapsed <= 0:
            continue
        quarters = (last_tick - first_tick) / reference.ticks_per_beat
        measured_bpm = 60 * quarters / elapsed
        if first_measure == last_measure:
            intervals_by_measure[first_measure].append(measured_bpm)
        else:
            left = bisect_left(measures, first_measure)
            right = bisect_right(measures, last_measure)
            for measure in measures[left:right]:
                boundary_intervals[measure].append(measured_bpm)

    tempos = []
    for measure in measures:
        local = intervals_by_measure[measure]
        # Si faltan entradas dentro del compás, usamos los intervalos que cruzan su límite.
        intervals = local or boundary_intervals[measure]
        tempos.append(MeasureTempo(measure, median(intervals) if intervals else None,
                                   len(intervals), approximate=len(local) < 2 and bool(intervals)))
    return tuple(tempos)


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
    actual = _performance_onsets(recorded.notes)
    aligned = _align(_reference_onsets(expected_notes, start_tick, seconds_per_tick), actual,
                     start_offset_seconds=start_offset_seconds)
    matches = _matched_notes(aligned, actual)
    partial_scope = ()
    notice = None
    reliable = _reliable_match(expected_notes, aligned, len(matches), len(recorded.notes))
    if len(matches) < len(expected_notes) or not reliable:
        part, diagnostic = _recognize_part(
            expected_notes, actual, aligned, matches, len(recorded.notes), start_tick, seconds_per_tick,
            infer_from_matches=not reliable, start_offset_seconds=start_offset_seconds,
        )
        if part is not None and (not reliable or len(part[2]) >= len(matches)):
            expected_notes, aligned, matches = part
            partial_scope = tuple(index for index, _ in expected_notes)
        elif not reliable:
            if diagnostic is None:
                return AnalysisResult(
                    len(expected_notes), len(recorded.notes), len(matches), bpm,
                    unreliable_reason="La toma está grabada. Se necesitan más coincidencias a lo largo del fragmento para evaluarla.",
                )
            expected_notes, aligned, matches = diagnostic
            partial_scope = tuple(index for index, _ in expected_notes)
            notice = "Se reconoce parte del fragmento. El resultado es orientativo."

    offset = start_offset_seconds
    if offset is None:
        offset = median(actual.time - expected.time for expected, actual in aligned[:3])

    issues = _note_issues(
        reference, expected_notes, recorded, matches, start_tick, end_tick,
        seconds_per_tick, offset, tolerance_ms,
    )
    return AnalysisResult(
        len(expected_notes), len(recorded.notes), len(matches), bpm,
        issues, _measure_tempos(reference, actual, aligned, start_tick=start_tick, end_tick=end_tick,
                                seconds_per_tick=seconds_per_tick),
        unreliable_reason=notice, partial_scope=partial_scope,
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
