"""Empaqueta el motor Python y las referencias MIDI de la web."""

import json
import sys
from importlib.metadata import distribution
from pathlib import Path
from shutil import copyfile
from urllib.parse import quote
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))

from practice_web.web_engine import reference_details


DIST = Path(__file__).with_name("dist")
REFERENCES = ROOT / "referencias_midi"
MIDI_EXTENSIONS = {".mid", ".midi"}
TITLES = {"anna-magdalena-20a": "Anna Magdalena 20a", "bwv791": "BWV 791", "vocalise1": "Vocalise 1"}
MODULES = (
    "piano_twin/__init__.py",
    "piano_twin/midi.py",
    "piano_twin/midi_notes.py",
    "piano_twin/recording.py",
    "practice_mate/__init__.py",
    "practice_mate/analysis.py",
    "practice_mate/feedback_text.py",
    "practice_mate/practice.py",
)

def build_engine():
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


def build_catalog():
    references = sorted(
        (path for path in REFERENCES.iterdir() if path.is_file() and path.suffix.lower() in MIDI_EXTENSIONS),
        key=lambda path: path.name.casefold(),
    )
    catalog = []
    for path in references:
        try:
            details = reference_details(path)
        except (OSError, ValueError, EOFError) as error:
            raise ValueError(f"No se puede incluir {path.name} en el catálogo: {error}") from error
        catalog.append({
            "id": path.name,
            "name": TITLES.get(path.stem.casefold(), path.stem.replace("-", " ").replace("_", " ").capitalize()),
            "url": f"ejercicios/{quote(path.name)}",
            **details,
        })

    exercises = DIST / "ejercicios"
    exercises.mkdir(exist_ok=True)
    for path in references:
        copyfile(path, exercises / path.name)
    (DIST / "ejercicios.json").write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    current_files = {path.name for path in references}
    for path in exercises.iterdir():
        if path.is_file() and path.suffix.lower() in MIDI_EXTENSIONS and path.name not in current_files:
            path.unlink()


def build():
    DIST.mkdir(exist_ok=True)
    build_catalog()
    build_engine()


if __name__ == "__main__":
    build()
