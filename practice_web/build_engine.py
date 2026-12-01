"""Empaqueta el motor Python y los ejercicios incluidos en la web."""

import json
from importlib.metadata import distribution
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import mido


ROOT = Path(__file__).resolve().parents[1]
DIST = Path(__file__).with_name("dist")
MODULES = (
    "piano_twin/__init__.py",
    "piano_twin/midi.py",
    "piano_twin/midi_notes.py",
    "piano_twin/recording.py",
    "practice_mate/__init__.py",
    "practice_mate/analysis.py",
    "practice_mate/practice.py",
)

EXERCISES = (
    ("primeros-pasos", "Primeros pasos", 80, (60, 62, 64, 65, 67, 65, 62, 60)),
    ("cambio-de-compas", "Cambio de compás", 90, (60, 64, 67, 64, 62, 65, 69, 62)),
)


def build():
    DIST.mkdir(exist_ok=True)
    with ZipFile(DIST / "engine.zip", "w", ZIP_DEFLATED) as archive:
        for module in MODULES:
            archive.write(ROOT / module, module)
        archive.write(Path(__file__).with_name("web_engine.py"), "web_engine.py")
        for dependency in ("mido", "packaging"):
            package = distribution(dependency)
            for entry in package.files:
                root = entry.parts[0]
                if "__pycache__" not in entry.parts and (
                    root == dependency or root.endswith(".dist-info")
                ):
                    archive.write(package.locate_file(entry), entry.as_posix())

    examples = DIST / "ejercicios"
    examples.mkdir(exist_ok=True)
    catalog = []
    for identifier, name, bpm, notes in EXERCISES:
        midi = mido.MidiFile(type=0, ticks_per_beat=480)
        track = midi.add_track(name)
        track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm)))
        track.append(mido.MetaMessage("time_signature", numerator=4, denominator=4))
        for index, note in enumerate(notes):
            track.append(mido.Message("note_on", note=note, velocity=77, time=120 if index else 0))
            track.append(mido.Message("note_off", note=note, time=360))
        track.append(mido.MetaMessage("end_of_track", time=120))
        relative = f"ejercicios/{identifier}.mid"
        midi.save(DIST / relative)
        catalog.append({"id": identifier, "name": name, "url": relative,
                        "first": 1, "last": 2, "bpm": bpm})
    (DIST / "ejercicios.json").write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    build()
