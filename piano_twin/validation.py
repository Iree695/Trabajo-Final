"""Mide el análisis de un ejercicio contra tomas MIDI anotadas."""

import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import mean

import mido

from practice_mate.analysis import compare_performance

from .midi_notes import read_midi_notes


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def validate(manifest: Path, split: str, tolerance_ms: float) -> dict:
    config = json.loads(manifest.read_text(encoding="utf-8-sig"))
    takes = [take for take in config["takes"] if take["split"] == split]
    if not takes:
        raise ValueError(f"No hay tomas en la partición {split}.")
    score = read_midi_notes(mido.MidiFile(manifest.parent / config["reference"]))
    tp = fp = fn = reliable_matches = annotated_tempos = 0
    tempo_errors = []
    results = []
    for take in takes:
        midi = read_midi_notes(mido.MidiFile(manifest.parent / take["file"]))
        result = compare_performance(
            score, midi, first_measure=config["first_measure"],
            last_measure=config["last_measure"], target_bpm=config["tempo_bpm"],
            tolerance_ms=tolerance_ms,
        )
        reliable_matches += result.reliable == take["reliable"]
        report = {"file": take["file"], "reliable": result.reliable,
                  "expected_reliable": take["reliable"]}
        if take["reliable"]:
            expected = Counter(
                (mark["kind"], mark["measure"], mark["pitch"]) for mark in take["issues"]
            )
            detected = Counter(
                (issue.kind, issue.position.measure, issue.pitch) for issue in result.issues
            )
            matched = (expected & detected).total()
            tp += matched
            fp += detected.total() - matched
            fn += expected.total() - matched
            report["expected_issues"] = expected.total()
            report["detected_issues"] = detected.total()
            report["matched_issues"] = matched

            measured = {tempo.measure: tempo.bpm for tempo in result.tempos if tempo.bpm is not None}
            for measure, bpm in take.get("tempo_by_measure", {}).items():
                annotated_tempos += 1
                if int(measure) in measured:
                    tempo_errors.append(abs(measured[int(measure)] - bpm))
        results.append(report)

    return {
        "split": split,
        "tolerance_ms": tolerance_ms,
        "take_count": len(takes),
        "reliability_correct": reliable_matches,
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "precision": _ratio(tp, tp + fp),
        "recall": _ratio(tp, tp + fn),
        "f1": _ratio(2 * tp, 2 * tp + fp + fn),
        "tempo_mae_bpm": mean(tempo_errors) if tempo_errors else None,
        "tempo_measured": len(tempo_errors),
        "tempo_annotated": annotated_tempos,
        "takes": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--split", choices=("calibration", "validation"), required=True)
    parser.add_argument("--tolerance-ms", type=float, default=100.0)
    args = parser.parse_args()
    try:
        result = validate(args.manifest, args.split, args.tolerance_ms)
    except (ValueError, OSError, EOFError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
