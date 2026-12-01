"""Redacta las correcciones que aparecen en los resultados de PracticeMate."""

from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass


NOTE_NAMES = ("Do", "Do sostenido", "Re", "Mi bemol", "Mi", "Fa",
              "Fa sostenido", "Sol", "La bemol", "La", "Si bemol", "Si")


@dataclass(frozen=True, slots=True)
class CorrectionGroup:
    measure: int
    beat: int | None
    instructions: tuple[str, ...]


def simple_note(pitch):
    return NOTE_NAMES[pitch % 12]


def is_close_substitution(wanted, played):
    return (wanted.position.measure == played.position.measure
            and abs(wanted.position.beat - played.position.beat) <= 0.25
            and abs(wanted.pitch - played.pitch) == 1)


def _note_list(pitches):
    names = [simple_note(pitch) for pitch in pitches]
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} y {names[-1]}"


def _extra_instruction(issue, note):
    context = issue.context
    if context is None:
        return f"Evita tocar {note} de más."
    if context.together:
        if issue.pitch in context.together:
            return f"Sonó {note} más de una vez en esa entrada. Toca {note} una sola vez."
        expected = _note_list(context.together)
        where = f"junto a {expected}" if len(context.together) == 1 else f"en la entrada de {expected}"
        if issue.pitch in context.after:
            following = _note_list(context.after)
            return f"Tocaste {note} {where}. La partitura pide tocar primero {expected} y después {following}."
        return f"Tocaste {note} {where}. En ese momento, toca solo {expected}."
    if context.before and context.after:
        before, after = _note_list(context.before), _note_list(context.after)
        return f"Sonó un {note} de más. La partitura pasa de {before} a {after}. Espera a que llegue {after}."
    if context.after:
        return f"Tocaste un {note} de más antes de {_note_list(context.after)}. Empieza por la nota de la partitura."
    if context.before:
        return f"Tocaste un {note} de más al final. Termina con {_note_list(context.before)}."
    return f"Sonó un {note} de más. Escucha el compás de la partitura y repite sus notas."


def _instruction(issue, status, replacement, with_reference):
    note = simple_note(issue.pitch)
    if status == "corrected":
        return {
            "missing": f"Esta vez sí tocaste {note}.",
            "extra": f"Esta vez evitaste tocar {note} de más.",
            "early": f"Esta vez tocaste {note} a tiempo.",
            "late": f"Esta vez tocaste {note} a tiempo.",
        }[issue.kind]

    if replacement:
        played = simple_note(replacement.pitch)
        text = f"Cambia {played} por {note}."
        if with_reference:
            text = f"Tocaste {played} donde la partitura pide {note}. {text}"
    elif with_reference:
        text = _extra_instruction(issue, note) if issue.kind == "extra" else {
            "missing": f"En la partitura va {note}. Añade esa nota.",
            "early": f"{note} sonó antes de tiempo. Tócala un poco después.",
            "late": f"{note} sonó tarde. Tócala un poco antes.",
        }[issue.kind]
    else:
        text = {
            "missing": f"Añade la nota {note}.",
            "extra": f"Evita tocar {note} de más.",
            "early": f"Toca {note} un poco después.",
            "late": f"Toca {note} un poco antes.",
        }[issue.kind]
    progress = {"improved": "Vas mejor. ", "worse": "Esta vez te alejaste más del ritmo. ",
                "new": "Esto apareció en esta toma. "}
    return progress.get(status, "") + text


def correction_groups(issues, changes=None, *, meters=(), with_reference=False):
    groups = defaultdict(list)
    rows = ([(change.current or change.previous, change.status) for change in changes]
            if changes is not None else [(issue, "") for issue in issues])
    for issue, status in rows:
        anchor = issue.context.anchor if with_reference and issue.context is not None else None
        position = anchor or issue.position
        groups[position.measure].append((issue, status, position))

    for measure, entries in sorted(groups.items()):
        extras = [(index, issue, status) for index, (issue, status, _) in enumerate(entries)
                  if issue.kind == "extra"]
        candidates = {
            index: [extra for extra, played, extra_status in extras
                    if extra_status == status and is_close_substitution(issue, played)]
            for index, (issue, status, _) in enumerate(entries)
            if issue.kind == "missing" and status != "corrected"
        }
        uses = Counter(extra for choices in candidates.values() for extra in choices)
        pairs = {index: choices[0] for index, choices in candidates.items()
                 if len(choices) == 1 and uses[choices[0]] == 1}
        replaced = set(pairs.values())
        meter = meters[bisect_right(meters, measure, key=lambda item: item.measure) - 1] if meters else None
        has_quarter_beats = meter is not None and (meter.numerator, meter.denominator) == (4, 4)
        grouped_messages = defaultdict(Counter)
        for index, (issue, status, position) in enumerate(entries):
            if index in replaced:
                continue
            beat = int(position.beat) if has_quarter_beats else None
            replacement = entries[pairs[index]][0] if index in pairs else None
            grouped_messages[beat][_instruction(issue, status, replacement, with_reference)] += 1
        for beat, messages in sorted(grouped_messages.items()):
            instructions = tuple(f"{text} Esto pasó {count} veces aquí." if count > 1 else text
                                 for text, count in messages.items())
            yield CorrectionGroup(measure, beat, instructions)
