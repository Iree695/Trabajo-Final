"""Adaptador entre la vista web y el motor de PracticeMate."""

import json
import re
from dataclasses import asdict
from pathlib import Path

import mido

from piano_twin.midi_notes import load_reference_midi, reference_fragment
from piano_twin.recording import TEMPO, TICKS_PER_BEAT
from practice_mate.feedback_text import issue_counts
from practice_mate.practice import PracticeTrainer


WORKDIR = Path("/")


def _assemble_take(events, duration):
    if not events:
        return None
    midi = mido.MidiFile(type=0, ticks_per_beat=TICKS_PER_BEAT)
    track = midi.add_track()
    track.append(mido.MetaMessage("set_tempo", tempo=TEMPO))
    previous_tick = 0
    for instant, data in events:
        message = mido.Message.from_bytes(data)
        if not hasattr(message, "channel"):
            continue
        tick = max(previous_tick, round(mido.second2tick(instant / 1000, TICKS_PER_BEAT, TEMPO)))
        track.append(message.copy(time=tick - previous_tick))
        previous_tick = tick
    last_tick = max(previous_tick, round(mido.second2tick(duration / 1000, TICKS_PER_BEAT, TEMPO)))
    track.append(mido.MetaMessage("end_of_track", time=last_tick - previous_tick))
    return midi


def _timeline(midi):
    if midi is None:
        return {"events": [], "duration": 0}
    if midi.type not in (0, 1) or midi.ticks_per_beat <= 0:
        raise ValueError("Elige un MIDI de tipo 0 o 1 con división por pulsos.")
    elapsed = 0.0
    events = []
    for message in midi:
        elapsed += message.time
        if not message.is_meta and hasattr(message, "channel"):
            events.append([round(elapsed * 1000, 3), message.bytes()])
    return {"events": events, "duration": round(elapsed * 1000, 3)}


def reference_details(path):
    _, score = load_reference_midi(path)
    measures = sorted({score.position(note.tick).measure for note in score.notes})
    meters = [{"measure": meter.measure, "quarter": meter.tick / score.ticks_per_beat,
               "numerator": meter.numerator, "denominator": meter.denominator}
              for meter in score.meters]
    return {"first": measures[0], "last": measures[-1], "bpm": score.initial_bpm,
            "measures": measures, "meters": meters}


def run_request(raw, *, workdir=None, history_dir=None):
    workdir = WORKDIR if workdir is None else workdir
    history_dir = workdir / "history" if history_dir is None else history_dir
    request = json.loads(raw)
    action = request["action"]
    match action:
        case "reference":
            response = reference_details(workdir / "reference.mid")
        case "fragment":
            _, score = load_reference_midi(workdir / "reference.mid")
            midi = reference_fragment(score, request["first"], request["last"], request["tempo"])
            response = _timeline(midi)
            if not response["events"]:
                raise ValueError("El fragmento no contiene notas para escuchar.")
        case "import":
            response = _timeline(mido.MidiFile(workdir / "import.mid"))
            if not response["events"]:
                raise ValueError("El archivo MIDI no contiene eventos para reproducir.")
        case "capture":
            take = _assemble_take(request["events"], request["duration"])
            if take is not None:
                take.save(workdir / "export.mid")
            response = {"hasMIDI": take is not None}
            if request.get("exercise") is not None:
                scope = request["history"]
                if not re.fullmatch(r"[a-z0-9-]{1,60}", scope):
                    raise ValueError("Identificador de historial inválido.")
                reference, _ = load_reference_midi(workdir / "reference.mid")
                trainer = PracticeTrainer(history_dir / f"{scope}.sqlite3")
                capture_id = trainer.archive_capture(take, request["source"], request["interrupted"])
                exercise = request["exercise"]
                result = trainer.evaluate(
                    reference, take, first_measure=exercise["first"], last_measure=exercise["last"],
                    target_bpm=exercise["tempo"], metronome_enabled=exercise["metronome"],
                    interrupted=request["interrupted"], capture_id=capture_id, auto_expand=True,
                    start_offset_seconds=request.get("startOffsetSeconds"),
                )
                feedback = asdict(result)
                for key, attempt in (("current", result.current), ("previous", result.previous)):
                    if attempt is not None:
                        counts = issue_counts(attempt.analysis.issues)
                        feedback[key]["counts"] = asdict(counts) | {"notes": counts.notes}
                response["feedback"] = feedback
        case _:
            raise ValueError("Operación de MIDI desconocida.")
    return json.dumps(response, ensure_ascii=False)
