"""Evalúa intentos, conserva el historial local y orienta la siguiente repetición."""

import json
import sqlite3
from collections import Counter, defaultdict, deque
from contextlib import closing
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from typing import Literal

import mido

from piano_twin.midi import note_name
from piano_twin.midi_notes import MidiNotes, MusicalPosition, read_midi_notes

from .analysis import AnalysisResult, MeasureTempo, NoteIssue, compare_performance
from .feedback_text import CorrectionGroup, correction_groups, note_substitutions, simple_note, substitution_names


MIN_TIMING_CHANGE_MS = 20
HISTORY_TIMING_TOLERANCE_MS = 100.0
PRACTICE_TIMING_TOLERANCE_MS = 175.0
TEMPO_DIFFERENCE_RATIO = 0.12


@dataclass(frozen=True, slots=True)
class PracticeAttempt:
    analysis: AnalysisResult
    recorded_at: str
    metronome_enabled: bool


@dataclass(frozen=True, slots=True)
class IssueChange:
    status: Literal["corrected", "new", "improved", "worse", "persistent"]
    previous: NoteIssue | None
    current: NoteIssue | None


@dataclass(frozen=True, slots=True)
class Recommendation:
    first_measure: int
    last_measure: int
    tempo_bpm: float
    use_metronome: bool
    reason: str


@dataclass(frozen=True, slots=True)
class PracticeFeedback:
    current: PracticeAttempt | None = None
    previous: PracticeAttempt | None = None
    changes: tuple[IssueChange, ...] = ()
    recommendation: Recommendation | None = None
    notice: str | None = None
    details: tuple[str, ...] = ()
    suggested_last_measure: int | None = None
    evaluated_last_measure: int | None = None
    corrections: tuple[CorrectionGroup, ...] = ()


class PracticeTrainer:
    def __init__(self, history_path: str | Path):
        self.history_path = Path(history_path)

    def archive_capture(self, take: mido.MidiFile | None, source: str,
                        interrupted: bool) -> int:
        payload = None
        consistency = "sin_eventos"
        if take is not None:
            stream = BytesIO()
            take.save(file=stream)
            payload = stream.getvalue()
            sounding = any(message.type == "note_on" and message.velocity > 0
                           for track in take.tracks for message in track)
            consistency = "con_notas" if sounding else "sin_notas"
        quality = "interrumpida" if interrupted else "cerrada"
        self.history_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.history_path)) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS captures (
                    id INTEGER PRIMARY KEY,
                    captured_at TEXT NOT NULL,
                    source TEXT NOT NULL,
                    quality TEXT NOT NULL,
                    consistency TEXT NOT NULL,
                    midi BLOB
                )
            """)
            cursor = db.execute(
                "INSERT INTO captures (captured_at, source, quality, consistency, midi) "
                "VALUES (?, ?, ?, ?, ?)",
                (datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                 source, quality, consistency, payload),
            )
            return cursor.lastrowid

    def evaluate(
        self,
        reference: mido.MidiFile,
        take: mido.MidiFile | None,
        *,
        first_measure: int = 1,
        last_measure: int | None = None,
        target_bpm: float | None = None,
        tolerance_ms: float | None = None,
        metronome_enabled: bool = False,
        interrupted: bool = False,
        start_offset_seconds: float | None = None,
        capture_id: int | None = None,
        auto_expand: bool = False,
    ) -> PracticeFeedback:
        if interrupted:
            return PracticeFeedback(notice="La grabación se interrumpió. Vuelve a grabar el fragmento.")
        if take is None:
            return PracticeFeedback(notice="No se registraron notas en el intento.")

        score = read_midi_notes(reference)
        if last_measure is None and score.notes:
            last_measure = score.position(score.notes[-1].tick).measure
        recorded = read_midi_notes(take)
        history_tolerance = HISTORY_TIMING_TOLERANCE_MS if tolerance_ms is None else tolerance_ms
        alignment_settings = dict(first_measure=first_measure, target_bpm=target_bpm,
                                  tolerance_ms=history_tolerance, start_offset_seconds=start_offset_seconds)
        analysis = compare_performance(score, recorded, last_measure=last_measure, **alignment_settings)
        evaluated_last_measure = None
        details = ()
        if not analysis.reliable:
            expanded = _suggest_later_end(score, recorded, last_measure, analysis, alignment_settings)
            if expanded is None:
                return _review_unreliable_take(score, recorded, first_measure, analysis)

            end, candidate = expanded
            summary = (f"En los compases {first_measure}–{end} coinciden {candidate.matched_notes} "
                       f"de las {analysis.recorded_notes} notas que tocaste.")
            if not auto_expand or candidate.matched_notes < 6:
                return PracticeFeedback(
                    notice="La toma encaja mejor con un fragmento más largo.",
                    details=(summary,), suggested_last_measure=end,
                )
            details = (f"Se amplió el análisis hasta el compás {end} porque la toma continuaba después del {last_measure}.",
                       summary)
            last_measure = evaluated_last_measure = end
            analysis = candidate

        signature = _exercise_key(
            score, first_measure, last_measure, analysis.target_bpm, history_tolerance, analysis.partial_scope,
        )
        current = PracticeAttempt(
            analysis, datetime.now(timezone.utc).isoformat(timespec="seconds"), metronome_enabled,
        )
        previous = self._record_attempt(signature, current, capture_id)
        if tolerance_ms is None:
            current = _apply_practice_tolerance(current)
            analysis = current.analysis
            if previous is not None:
                previous = _apply_practice_tolerance(previous)
        changes = _compare_issues(previous.analysis.issues, analysis.issues) if previous else ()
        corrections = tuple(correction_groups(analysis.issues, changes if previous else None, meters=score.meters))
        recommendation = _recommend(analysis, first_measure, meters=score.meters)
        return PracticeFeedback(current, previous, changes, recommendation,
                                details=details, evaluated_last_measure=evaluated_last_measure,
                                corrections=corrections)

    def _record_attempt(
        self, signature: str, current: PracticeAttempt, capture_id: int | None
    ) -> PracticeAttempt | None:
        self.history_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.history_path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""
                CREATE TABLE IF NOT EXISTS attempts (
                    id INTEGER PRIMARY KEY,
                    exercise_key TEXT NOT NULL,
                    recorded_at TEXT NOT NULL,
                    metronome INTEGER NOT NULL,
                    analysis TEXT NOT NULL,
                    capture_id INTEGER
                )
            """)
            columns = {column[1] for column in db.execute("PRAGMA table_info(attempts)")}
            if "capture_id" not in columns:
                db.execute("ALTER TABLE attempts ADD COLUMN capture_id INTEGER")
            previous = db.execute(
                "SELECT analysis, recorded_at, metronome FROM attempts "
                "WHERE exercise_key = ? ORDER BY id DESC LIMIT 1",
                (signature,),
            ).fetchone()
            db.execute(
                "INSERT INTO attempts (exercise_key, recorded_at, metronome, analysis, capture_id) "
                "VALUES (?, ?, ?, ?, ?)",
                (signature, current.recorded_at, int(current.metronome_enabled),
                 json.dumps(asdict(current.analysis)), capture_id),
            )
        if previous is None:
            return None
        payload, recorded_at, metronome = previous
        raw = json.loads(payload)
        issues = []
        for issue in raw.pop("issues"):
            issue.pop("context", None)  # Detalle de presentación guardado por versiones anteriores.
            position = MusicalPosition(**issue.pop("position"))
            issues.append(NoteIssue(position=position, **issue))
        tempos = tuple(MeasureTempo(**tempo) for tempo in raw.pop("tempos"))
        partial_scope = tuple(raw.pop("partial_scope", ()))
        return PracticeAttempt(
            AnalysisResult(issues=tuple(issues), tempos=tempos, partial_scope=partial_scope, **raw),
            recorded_at, bool(metronome),
        )


def _suggest_later_end(score, recorded, last_measure, result, settings):
    if result.matched_notes < 3 or result.recorded_notes - result.matched_notes < 2:
        return None
    score_end = score.position(score.notes[-1].tick).measure
    best = None
    best_count = result.matched_notes + 1
    for end in range(last_measure + 1, min(last_measure + 2, score_end) + 1):
        try:
            candidate = compare_performance(score, recorded, last_measure=end, **settings)
        except ValueError:
            # El siguiente compás podría exceder el límite de tamaño del análisis.
            break
        if candidate.reliable and candidate.matched_notes > best_count:
            best = (end, candidate)
            best_count = candidate.matched_notes
    return best


def _apply_practice_tolerance(attempt: PracticeAttempt) -> PracticeAttempt:
    # Conservamos el umbral del historial y aplicamos el nuevo margen a ambos intentos.
    issues = tuple(issue for issue in attempt.analysis.issues
                   if issue.deviation_ms is None or abs(issue.deviation_ms) > PRACTICE_TIMING_TOLERANCE_MS)
    return replace(attempt, analysis=replace(attempt.analysis, issues=issues))


def _diagnostic_details(result: AnalysisResult) -> tuple[str, ...]:
    if not result.partial_scope:
        return (f"Se grabaron {result.recorded_notes} notas. Coincidieron {result.matched_notes} con la referencia.",
                "Escucha el inicio de la referencia y comprueba el compás seleccionado antes de repetir.")

    summary = (f"Coincidieron {result.matched_notes} de las {result.reference_notes} notas "
               "de la parte más parecida de la referencia.")
    pairs = note_substitutions([(issue, "") for issue in result.issues])
    if pairs:
        expected_index, played_index = next(iter(pairs.items()))
        expected = result.issues[expected_index]
        wanted, played = substitution_names(expected, result.issues[played_index])
        return (summary, f"En el compás {expected.position.measure}, prueba a cambiar {played} por {wanted}.")
    missing = [issue for issue in result.issues if issue.kind == "missing"]
    if missing:
        note = missing[0]
        return (summary, f"Escucha el compás {note.position.measure} y fíjate en dónde suena "
                f"{simple_note(note.pitch)}.")
    return (summary, "Escucha la toma y compárala con el fragmento antes de repetir.")


def _review_unreliable_take(score, recorded, first_measure, analysis):
    if not recorded.notes:
        return PracticeFeedback(notice=analysis.unreliable_reason)

    played = ", ".join(note_name(note.pitch) for note in recorded.notes[:8])
    opening = [f"Notas registradas al inicio · {played}."]
    start = score.measure_start(first_measure)
    expected = (tuple(score.notes[index] for index in analysis.partial_scope) if analysis.partial_scope
                else tuple(note for note in score.notes if note.tick >= start))
    if expected:
        chord = dict.fromkeys(note_name(note.pitch) for note in expected if note.tick == expected[0].tick)
        opening.append(f"Primera entrada de la referencia evaluada · {', '.join(chord)}.")

    if analysis.recorded_notes <= 4 and analysis.matched_notes >= 3:
        return PracticeFeedback(
            notice="La toma es breve para evaluar el fragmento.",
            details=(f"El piano registró {analysis.recorded_notes} notas.", *opening,
                     "Toca hasta el final del tramo elegido o practica un solo compás."),
        )

    details = (*_diagnostic_details(analysis), *opening)
    estimates = ", ".join(f"compás {tempo.measure}, {tempo.bpm:.0f} BPM"
                          for tempo in analysis.tempos if tempo.bpm is not None)
    if estimates:
        details += (f"Tempo orientativo · {estimates}.",)
    return PracticeFeedback(notice=analysis.unreliable_reason, details=details)


def _exercise_key(
    score: MidiNotes, first: int, last: int | None, bpm: float, tolerance_ms: float,
    partial_scope: tuple[int, ...] = (),
) -> str:
    signature = (
        score.ticks_per_beat,
        [(meter.tick, meter.numerator, meter.denominator) for meter in score.meters],
        [(note.tick, note.pitch) for note in score.notes],
        first, last, float(bpm), float(tolerance_ms),
    )
    if partial_scope:
        signature += (partial_scope,)
    return sha256(json.dumps(signature).encode("utf-8")).hexdigest()


def _issue_key(issue: NoteIssue) -> tuple:
    if issue.kind == "extra":
        return ("extra", issue.position.measure, round(issue.position.beat * 4), issue.pitch)
    if issue.deviation_ms is not None:
        return ("timing", issue.reference_index)
    return (issue.kind, issue.reference_index)


def _compare_issues(
    previous: tuple[NoteIssue, ...], current: tuple[NoteIssue, ...]
) -> tuple[IssueChange, ...]:
    remaining = defaultdict(deque)
    for issue in previous:
        remaining[_issue_key(issue)].append(issue)

    changes = []
    for issue in current:
        candidates = remaining.get(_issue_key(issue))
        if not candidates:
            changes.append(IssueChange("new", None, issue))
            continue
        before = candidates.popleft()
        status = "persistent"
        if before.deviation_ms is not None and issue.deviation_ms is not None:
            difference = abs(issue.deviation_ms) - abs(before.deviation_ms)
            if difference >= MIN_TIMING_CHANGE_MS:
                status = "worse"
            elif difference <= -MIN_TIMING_CHANGE_MS:
                status = "improved"
        changes.append(IssueChange(status, before, issue))

    changes.extend(IssueChange("corrected", issue, None)
                   for candidates in remaining.values() for issue in candidates)
    return tuple(sorted(changes, key=lambda change: (
        (change.current or change.previous).position.measure,
        (change.current or change.previous).position.beat,
    )))


def _recommend(result: AnalysisResult, first_measure: int, *, meters) -> Recommendation | None:
    goal = result.target_bpm
    tempos = {tempo.measure: tempo.bpm for tempo in result.tempos
              if tempo.bpm is not None and not tempo.approximate}
    largest_difference = 0.0
    tempo_advice = None
    for measure, bpm in tempos.items():
        difference = abs(bpm - goal)
        if difference >= goal * TEMPO_DIFFERENCE_RATIO and difference > largest_difference:
            largest_difference = difference
            previous_bpm = tempos.get(measure - 1)
            observation = f"En el compás {measure} tocaste a unos {bpm:.0f} BPM."
            if previous_bpm is not None and abs(bpm - previous_bpm) >= goal * TEMPO_DIFFERENCE_RATIO:
                observation = f"Del compás {measure - 1} al {measure} pasaste de {previous_bpm:.0f} a {bpm:.0f} BPM."
            tempo_advice = Recommendation(
                max(first_measure, measure - 1), measure, goal, True,
                f"{observation} "
                f"Pon el metrónomo a {goal:g} BPM y toca siguiendo los clics.",
            )
    if tempo_advice:
        return tempo_advice

    replacements = set(note_substitutions([(issue, "") for issue in result.issues]).values())
    counts = Counter(issue.position.measure for index, issue in enumerate(result.issues)
                     if index not in replacements)
    if not counts:
        return None
    measure, _ = counts.most_common(1)[0]
    corrections = next(correction_groups(
        (issue for issue in result.issues if issue.position.measure == measure), meters=meters,
    ))
    return Recommendation(measure, measure, goal, False,
                          f"Vuelve a tocar el compás {measure}. {corrections.instructions[0]}")
