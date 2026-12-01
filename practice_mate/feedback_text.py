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


def _instruction(issue, status, replacement):
    note = simple_note(issue.pitch)
    if status == "corrected":
        return {
            "missing": f"Esta vez sí tocaste {note}.",
            "extra": f"Esta vez evitaste tocar {note} de más.",
            "early": f"Esta vez tocaste {note} a tiempo.",
            "late": f"Esta vez tocaste {note} a tiempo.",
        }[issue.kind]

    if issue.kind == "missing" and replacement is None:
        start = "Esta vez faltó" if status == "new" else "Faltó"
        return f"{start} {note} de la octava {issue.pitch // 12 - 1}. Toca esa nota."

    text = (f"Cambia {simple_note(replacement.pitch)} por {note}." if replacement else {
        "extra": f"Evita tocar {note} de más.",
        "early": f"Toca {note} un poco después.",
        "late": f"Toca {note} un poco antes.",
    }[issue.kind])
    progress = {"improved": "Vas mejor. ", "worse": "Esta vez te alejaste más del ritmo. ",
                "new": "Esto apareció en esta toma. "}
    return progress.get(status, "") + text


def correction_groups(issues, changes=None, *, meters=()):
    groups = defaultdict(list)
    rows = ([(change.current or change.previous, change.status) for change in changes]
            if changes is not None else [(issue, "") for issue in issues])
    for issue, status in rows:
        groups[issue.position.measure].append((issue, status))

    for measure, entries in sorted(groups.items()):
        extras = [(index, issue, status) for index, (issue, status) in enumerate(entries)
                  if issue.kind == "extra"]
        candidates = {
            index: [extra for extra, played, extra_status in extras
                    if extra_status == status and is_close_substitution(issue, played)]
            for index, (issue, status) in enumerate(entries)
            if issue.kind == "missing" and status != "corrected"
        }
        uses = Counter(extra for choices in candidates.values() for extra in choices)
        pairs = {index: choices[0] for index, choices in candidates.items()
                 if len(choices) == 1 and uses[choices[0]] == 1}
        replaced = set(pairs.values())
        meter = meters[bisect_right(meters, measure, key=lambda item: item.measure) - 1] if meters else None
        has_quarter_beats = meter is not None and (meter.numerator, meter.denominator) == (4, 4)
        grouped_messages = defaultdict(Counter)
        for index, (issue, status) in enumerate(entries):
            if index in replaced:
                continue
            beat = int(issue.position.beat) if has_quarter_beats else None
            replacement = entries[pairs[index]][0] if index in pairs else None
            grouped_messages[beat][_instruction(issue, status, replacement)] += 1
        for beat, messages in sorted(grouped_messages.items()):
            instructions = tuple(f"{text} Esto pasó {count} veces aquí." if count > 1 else text
                                 for text, count in messages.items())
            yield CorrectionGroup(measure, beat, instructions)
