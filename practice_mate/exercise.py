"""Configuración y resultado del modo ejercicio del gemelo."""

import sqlite3
from dataclasses import dataclass

from PySide6.QtCore import QObject, QRunnable, Signal
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QHBoxLayout,
    QPushButton, QSpinBox, QTextEdit, QVBoxLayout,
)

from piano_twin.midi import note_name

from .practice import PracticeFeedback


@dataclass(frozen=True, slots=True)
class ExerciseSettings:
    first_measure: int
    last_measure: int
    tempo_bpm: float
    metronome: bool = False


class _EvaluationSignals(QObject):
    finished = Signal(object)


class ExerciseEvaluation(QRunnable):
    def __init__(self, trainer, reference, capture, settings):
        super().__init__()
        self.signals = _EvaluationSignals()
        self.trainer = trainer
        self.reference = reference
        self.capture = capture
        self.settings = settings

    def run(self):
        try:
            capture_id = self.trainer.archive_capture(
                self.capture.midi, self.capture.source, self.capture.interrupted,
            )
            feedback = self.trainer.evaluate(
                self.reference, self.capture.midi,
                first_measure=self.settings.first_measure,
                last_measure=self.settings.last_measure,
                target_bpm=self.settings.tempo_bpm,
                metronome_enabled=self.settings.metronome,
                interrupted=self.capture.interrupted,
                capture_id=capture_id,
            )
        except (ValueError, OSError, sqlite3.Error) as error:
            feedback = PracticeFeedback(notice=f"No se pudo analizar la toma. {error}")
        self.signals.finished.emit(feedback)


class ExerciseSetup(QDialog):
    def __init__(self, settings, max_measure, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Configurar ejercicio")
        form = QFormLayout(self)
        self.first = QSpinBox(minimum=1, maximum=max_measure, value=settings.first_measure)
        self.last = QSpinBox(minimum=settings.first_measure, maximum=max_measure,
                             value=settings.last_measure)
        self.bpm = QDoubleSpinBox(minimum=1, maximum=600, decimals=1,
                                  value=settings.tempo_bpm, suffix=" BPM")
        self.click = QCheckBox("Activar metrónomo durante la grabación",
                               checked=settings.metronome)
        self.first.valueChanged.connect(self.last.setMinimum)
        form.addRow("Primer compás", self.first)
        form.addRow("Último compás", self.last)
        form.addRow("Tempo objetivo (negras por minuto)", self.bpm)
        form.addRow(self.click)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Activar ejercicio")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def settings(self) -> ExerciseSettings:
        return ExerciseSettings(self.first.value(), self.last.value(),
                                self.bpm.value(), self.click.isChecked())


class ExerciseResult(QDialog):
    apply_recommendation = Signal()
    prepare_repeat = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Resultado del ejercicio")
        self.resize(710, 410)
        layout = QVBoxLayout(self)
        self.details = QTextEdit(readOnly=True)
        self.details.setAccessibleName("Comparación, incidencias y recomendación")
        layout.addWidget(self.details)
        self.apply_button = QPushButton("Aplicar recomendación")
        self.with_click = QPushButton("Repetir con metrónomo")
        self.without_click = QPushButton("Repetir sin metrónomo")
        self.apply_button.clicked.connect(lambda: self.apply_recommendation.emit())
        self.with_click.clicked.connect(lambda: self.prepare_repeat.emit(True))
        self.without_click.clicked.connect(lambda: self.prepare_repeat.emit(False))
        buttons = QHBoxLayout()
        for button in (self.apply_button, self.with_click, self.without_click):
            buttons.addWidget(button)
        layout.addLayout(buttons)

    def show_feedback(self, feedback: PracticeFeedback, settings: ExerciseSettings):
        self.details.setPlainText(format_exercise_feedback(feedback, settings))
        self.details.moveCursor(QTextCursor.MoveOperation.Start)
        self.apply_button.setEnabled(feedback.recommendation is not None)
        self.show()


def format_exercise_feedback(feedback: PracticeFeedback, settings: ExerciseSettings) -> str:
    header, sections = exercise_feedback_sections(feedback, settings)
    if feedback.notice:
        return "\n\n".join((header, feedback.notice, *feedback.details))
    return "\n\n".join([header, *("\n".join([title, *rows]) for title, rows in sections)])


def exercise_feedback_sections(feedback: PracticeFeedback, settings: ExerciseSettings):
    header = (f"Compases {settings.first_measure}–{settings.last_measure} "
              f"· Objetivo {settings.tempo_bpm:g} BPM")
    if feedback.notice:
        return header, []

    current = feedback.current.analysis
    if current.partial_scope:
        header += " · Evaluación de la parte reconocida"
    previous = feedback.previous.analysis if feedback.previous else None
    comparison = []
    if previous is not None:
        previous_notes = sum(issue.kind in ("missing", "extra") for issue in previous.issues)
        current_notes = sum(issue.kind in ("missing", "extra") for issue in current.issues)
        comparison.append(f"Errores de nota: {previous_notes} → {current_notes}.")
        comparison.append(f"Errores de ritmo: {len(previous.issues) - previous_notes}"
                          f" → {len(current.issues) - current_notes}.")
        comparison.append(f"Notas emparejadas: {previous.matched_notes}/{previous.reference_notes}"
                          f" → {current.matched_notes}/{current.reference_notes}.")
        previous_click = "con" if feedback.previous.metronome_enabled else "sin"
        current_click = "con" if feedback.current.metronome_enabled else "sin"
        comparison.append(
            f"Intento anterior {previous_click} metrónomo. Actual {current_click} metrónomo."
        )
    else:
        comparison.append("Primer intento comparable. Se muestran los resultados frente a la referencia.")
        comparison.append(f"Notas emparejadas: {current.matched_notes}/{current.reference_notes}.")

    changes_title = "Qué cambió" if previous is not None else "Incidencias por compás y pulso"
    kinds = {"missing": "falta", "extra": "sobra", "early": "adelantada", "late": "retrasada"}
    statuses = {"corrected": "corregida", "new": "nueva", "improved": "mejorada",
                "worse": "empeorada", "persistent": "persiste"}
    changes = ([(change.current or change.previous, statuses[change.status])
                for change in feedback.changes] if previous else
               [(issue, "") for issue in current.issues])
    differences = []
    for issue, status in changes:
        position = issue.position
        timing = f" ({issue.deviation_ms:+.0f} ms)" if issue.deviation_ms is not None else ""
        change = f" · {status}" if status else ""
        differences.append(f"Compás {position.measure}, pulso {position.beat:.2f} · "
                           f"{note_name(issue.pitch)} {kinds[issue.kind]}{timing}{change}")
    if not differences:
        differences.append("Sin incidencias.")

    tempos = []
    if current.tempos:
        before = {tempo.measure: tempo.bpm for tempo in previous.tempos} if previous else {}
        for tempo in current.tempos:
            prior = f"{before[tempo.measure]:.0f} → " if tempo.measure in before else ""
            tempos.append(f"Compás {tempo.measure} · {prior}{tempo.bpm:.0f} BPM")
    else:
        tempos.append("Se necesitan al menos dos intervalos emparejados dentro de un compás.")

    if advice := feedback.recommendation:
        click = "con metrónomo" if advice.use_metronome else "sin metrónomo"
        recommendation = (f"{advice.reason} Compases {advice.first_measure}–{advice.last_measure} "
                          f"a {advice.tempo_bpm:g} BPM, {click}.")
    else:
        recommendation = "El intento no presenta incidencias dentro de la tolerancia del ejercicio."
    return header, [
        ("Comparación de intentos", comparison),
        (changes_title, differences),
        ("Tempo por compás", tempos),
        ("Qué practicar", [recommendation]),
    ]
