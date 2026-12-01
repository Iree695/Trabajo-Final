"""Redacta las correcciones que aparecen en los resultados de PracticeMate."""

from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import floor, isclose

from .analysis import NoteIssue


NOTE_NAMES = ("Do", "Do sostenido", "Re", "Mi bemol", "Mi", "Fa",
              "Fa sostenido", "Sol", "La bemol", "La", "Si bemol", "Si")


@dataclass(frozen=True, slots=True)
class CorrectionGroup:
    measure: int
    beat: int | None
    instructions: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class IssueCounts:
    wrong: int
    missing: int
    extra: int
    rhythm: int

    @property
    def notes(self) -> int:
        return self.wrong + self.missing + self.extra


def simple_note(pitch):
    return NOTE_NAMES[pitch % 12]


def substitution_names(wanted, played):
    expected, actual = simple_note(wanted.pitch), simple_note(played.pitch)
    if expected == actual:
        expected = f"{expected} de la octava {wanted.pitch // 12 - 1}"
        actual = f"{actual} de la octava {played.pitch // 12 - 1}"
    return expected, actual


def note_substitutions(entries):
    extras = defaultdict(list)
    for index, (issue, status) in enumerate(entries):
        if issue.kind == "extra":
            extras[issue.position.measure, status == "corrected"].append((index, issue))
    # Una pareja inequívoca en el mismo momento puede ser una nota equivocada.
    # Si hay varias posibilidades, las notas faltantes y las de más se muestran por separado.
    candidates = {
        index: [extra for extra, played in extras[issue.position.measure, status == "corrected"]
                if issue.pitch != played.pitch
                and abs(issue.position.beat - played.position.beat) <= 0.25]
        for index, (issue, status) in enumerate(entries)
        if issue.kind == "missing"
    }
    uses = Counter(extra for choices in candidates.values() for extra in choices)
    return {index: choices[0] for index, choices in candidates.items()
            if len(choices) == 1 and uses[choices[0]] == 1}


def issue_counts(issues: tuple[NoteIssue, ...]) -> IssueCounts:
    kinds = Counter(issue.kind for issue in issues)
    wrong = len(note_substitutions([(issue, "") for issue in issues]))
    return IssueCounts(wrong, kinds["missing"] - wrong, kinds["extra"] - wrong,
                       kinds["early"] + kinds["late"])


def _timing_instruction(issue, note, meter):
    compound = meter is not None and meter.denominator >= 8 and meter.numerator >= 6 and meter.numerator % 3 == 0
    expected_pulse = 1 + (issue.position.beat - 1) / (3 if compound else 1)
    if isclose(expected_pulse, round(expected_pulse), abs_tol=1e-6):
        direction = "antes" if issue.kind == "early" else "después"
        return (f"Tocaste {note} {direction} del clic. "
                f"Pulsa esa tecla justo cuando suene el clic del pulso {round(expected_pulse)}.")

    pulse = floor(expected_pulse)
    fraction = expected_pulse - pulse
    timing = "antes de tiempo" if issue.kind == "early" else "tarde"
    if isclose(fraction, 0.5, abs_tol=1e-6):
        cue = f"Pulsa esa tecla a mitad del pulso {pulse}, entre ese clic y el siguiente."
    else:
        cue = (f"Escucha el compás {issue.position.measure} de la referencia "
               f"y copia el momento en que entra esa nota dentro del pulso {pulse}.")
        for offset, parts, entry in [(0.25, "cuatro", "segunda"), (0.75, "cuatro", "cuarta"),
                                     (1 / 3, "tres", "segunda"), (2 / 3, "tres", "tercera")]:
            if isclose(fraction, offset, abs_tol=1e-6):
                cue = (f"Divide el pulso {pulse} en {parts} partes iguales. "
                       f"Pulsa esa tecla al empezar la {entry} parte.")
                break
    return f"Tocaste {note} {timing}. {cue}"


def _instruction(issue, status, replacement, meter, *, identify_octave=False):
    note = simple_note(issue.pitch)
    if identify_octave:
        note = f"{note} de la octava {issue.pitch // 12 - 1}"
    if replacement:
        wanted, played = substitution_names(issue, replacement)
        if status == "corrected":
            return f"Esta vez tocaste {wanted} en lugar de {played}."
        prefix = "Esto apareció en esta toma. " if status == "new" else ""
        return f"{prefix}Cambia {played} por {wanted}."

    if status == "corrected":
        return {
            "missing": f"Esta vez sí tocaste {note}.",
            "extra": f"Esta vez evitaste tocar {note} de más.",
            "early": f"Esta vez tocaste {note} a tiempo.",
            "late": f"Esta vez tocaste {note} a tiempo.",
        }[issue.kind]

    if issue.kind == "missing":
        start = "Esta vez faltó" if status == "new" else "Faltó"
        return f"{start} {note} de la octava {issue.pitch // 12 - 1}. Toca esa nota."

    text = (f"Evita tocar {note} de más." if issue.kind == "extra"
            else _timing_instruction(issue, note, meter))
    progress = {"improved": "Vas mejor. ", "worse": "Esta vez te alejaste más del ritmo. ",
                "new": "Esto apareció en esta toma. "}
    return progress.get(status, "") + text


def correction_groups(issues, changes=None, *, meters=()):
    groups = defaultdict(list)
    rows = ([(change.current or change.previous, change.status) for change in changes]
            if changes is not None else [(issue, "") for issue in issues])
    previous = [(change.previous, "") for change in changes if change.previous is not None] if changes else []
    previous_pairs = {(previous[missing][0], previous[extra][0])
                      for missing, extra in note_substitutions(previous).items()}
    for issue, status in rows:
        groups[issue.position.measure].append((issue, status))

    for measure, entries in sorted(groups.items()):
        pairs = {missing: extra for missing, extra in note_substitutions(entries).items()
                 if entries[missing][1] != "corrected"
                 or (entries[missing][0], entries[extra][0]) in previous_pairs}
        replaced = set(pairs.values())
        meter = meters[bisect_right(meters, measure, key=lambda item: item.measure) - 1] if meters else None
        has_quarter_beats = meter is not None and (meter.numerator, meter.denominator) == (4, 4)
        grouped_messages = defaultdict(Counter)
        timing_pitches = defaultdict(set)
        for issue, _ in entries:
            if issue.kind in ("early", "late"):
                timing_pitches[issue.position.beat, issue.pitch % 12].add(issue.pitch)

        for index, (issue, status) in enumerate(entries):
            if index in replaced:
                continue
            beat = int(issue.position.beat) if has_quarter_beats else None
            replacement = None
            if index in pairs:
                replacement, replacement_status = entries[pairs[index]]
                if replacement_status == "new":
                    status = "new"
            timing = issue.kind in ("early", "late")
            identify_octave = len(timing_pitches.get((issue.position.beat, issue.pitch % 12), ())) > 1
            text = _instruction(issue, status, replacement, meter, identify_octave=timing and identify_octave)
            if timing:
                grouped_messages[beat][text] = 1
            else:
                grouped_messages[beat][text] += 1
        for beat, messages in sorted(grouped_messages.items()):
            instructions = tuple(f"{text} Esto pasó {count} veces aquí." if count > 1 else text
                                 for text, count in messages.items())
            yield CorrectionGroup(measure, beat, instructions)
