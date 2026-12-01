"""Ventana de PracticeMate accesible desde el gemelo."""

from html import escape
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractSpinBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QFrame, QHBoxLayout, QLabel,
    QPushButton, QSpinBox, QStackedWidget, QTextEdit, QVBoxLayout, QWidget,
)

from piano_twin.keyboard import PianoKeyboard
from piano_twin.midi import MidiEvent, note_name
from piano_twin.midi_notes import load_reference_midi

from .exercise import ExerciseSettings, exercise_feedback_sections
from .practice import PracticeFeedback


STYLE = """
QDialog#practice { background: #f1f5f2; color: #183328; }
QFrame#navigation { background: #ffffff; border-bottom: 1px solid #d9e4dd; }
QFrame#card { background: #ffffff; border: 1px solid #d9e4dd; border-radius: 12px; }
QLabel { color: #183328; font-size: 15px; }
QLabel#brand { font-size: 22px; font-weight: 700; }
QLabel#heading { font-size: 36px; font-weight: 700; }
QLabel#source { background: #e2ece7; border-radius: 8px; padding: 6px 10px; }
QLabel#notice { background: #fce8e5; color: #842c21; border: 1px solid #e9b6ad;
                border-radius: 7px; padding: 9px; }
QComboBox, QSpinBox, QDoubleSpinBox, QPushButton {
    background: #ffffff; color: #183328; border: 1px solid #aebfb5;
    border-radius: 7px; padding: 7px 10px; font-size: 15px;
}
QComboBox QAbstractItemView { background: #ffffff; color: #183328;
                             selection-background-color: #dceedf;
                             selection-color: #183328; }
QPushButton:hover { background: #e4f2e9; }
QPushButton#start { background: #166d48; border-color: #166d48; color: #ffffff;
                    padding: 9px 14px; font-weight: 700; }
QPushButton#start:hover { background: #105537; }
QPushButton#start:disabled { background: #d9e3dc; border-color: #c1cfc5; color: #42584a; }
QPushButton:focus, QComboBox:focus, QAbstractSpinBox:focus { border-color: #166d48; }
QTextEdit { background: #ffffff; color: #183328; border: 1px solid #d9e4dd;
            border-radius: 10px; padding: 16px; font-size: 15px; }
"""


class PracticeWindow(QDialog):
    start_requested = Signal()
    connection_requested = Signal()
    finish_recording_requested = Signal()
    metronome_requested = Signal()
    repeat_requested = Signal(bool)
    preparation_requested = Signal()
    finish_requested = Signal()

    def __init__(self, library: Path, reference: Path | None, settings: ExerciseSettings | None,
                 parent=None):
        super().__init__(parent, Qt.WindowType.Window)
        self.setObjectName("practice")
        self.setWindowTitle("PracticeMate")
        self.setStyleSheet(STYLE)
        self.setMinimumSize(740, 540)
        self.resize(1040, 700)
        self.reference = None
        self.source_available = False

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        navigation = QFrame(objectName="navigation")
        header = QHBoxLayout(navigation)
        header.setContentsMargins(36, 16, 36, 16)
        brand = QLabel("PracticeMate", objectName="brand")
        self.source = QLabel(objectName="source")
        back = QPushButton("Volver al Gemelo")
        back.clicked.connect(self.close)
        header.addWidget(brand, 1)
        header.addWidget(self.source)
        header.addWidget(back)
        root.addWidget(navigation)

        body = QHBoxLayout()
        body.setContentsMargins(32, 30, 32, 26)
        self.pages = QStackedWidget()
        self.pages.setMaximumWidth(950)
        body.addStretch()
        body.addWidget(self.pages, 5)
        body.addStretch()
        root.addLayout(body, 1)

        self.prepare_page = QWidget()
        layout = QVBoxLayout(self.prepare_page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(18)
        layout.addWidget(QLabel("Preparar ejercicio", objectName="heading"))

        self.exercise = QComboBox()
        self.exercise.setPlaceholderText("Selecciona un ejercicio")
        paths = sorted((path for path in library.iterdir()
                        if path.is_file() and path.suffix.lower() in (".mid", ".midi")),
                       key=lambda path: path.name.casefold()) if library.is_dir() else []
        if reference is not None and reference not in paths:
            paths.append(reference)
        for path in paths:
            self.exercise.addItem(path.stem.replace("_", " "), str(path))
        self.exercise.setCurrentIndex(-1)

        self.first = QSpinBox(minimum=1)
        self.first.setAccessibleName("Primer compás")
        self.last = QSpinBox(minimum=1)
        self.last.setAccessibleName("Último compás")
        self.bpm = QDoubleSpinBox(minimum=1, maximum=600, decimals=1, value=100, suffix=" BPM")
        for field in (self.first, self.last, self.bpm):
            field.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        for field in (self.first, self.last):
            field.setMinimumWidth(60)
        self.bpm.setMaximumWidth(190)
        fragment = QHBoxLayout()
        fragment.setSpacing(9)
        fragment.addWidget(self.first)
        fragment.addWidget(QLabel("a"))
        fragment.addWidget(self.last)
        fragment.addStretch()
        card = QFrame(objectName="card")
        form = QFormLayout(card)
        form.setContentsMargins(24, 23, 24, 23)
        form.setHorizontalSpacing(22)
        form.setVerticalSpacing(16)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.addRow("Ejercicio", self.exercise)
        form.addRow("Fragmento (compases)", fragment)
        form.addRow("Tempo objetivo", self.bpm)
        layout.addWidget(card)

        self.notice = QLabel(wordWrap=True, objectName="notice")
        self.notice.hide()
        layout.addWidget(self.notice)
        footer = QHBoxLayout()
        self.retry_button = QPushButton("Volver a comprobar conexión")
        self.retry_button.hide()
        self.start_button = QPushButton("Empezar intento", objectName="start")
        footer.addWidget(self.retry_button)
        footer.addStretch()
        footer.addWidget(self.start_button)
        layout.addLayout(footer)
        layout.addStretch()
        self.pages.addWidget(self.prepare_page)
        self._build_recording_page()
        self._build_result_page()

        self.first.valueChanged.connect(self.last.setMinimum)
        self.exercise.currentIndexChanged.connect(self.load_exercise)
        self.start_button.clicked.connect(lambda: self.start_requested.emit())
        self.retry_button.clicked.connect(lambda: self.connection_requested.emit())
        self.load_exercise()
        if reference is not None:
            self.exercise.setCurrentIndex(self.exercise.findData(str(reference)))
        if self.reference is not None and settings is not None:
            self.first.setValue(settings.first_measure)
            self.last.setValue(settings.last_measure)
            self.bpm.setValue(settings.tempo_bpm)

    def _build_recording_page(self):
        self.recording_page = QWidget()
        layout = QVBoxLayout(self.recording_page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        layout.addWidget(QLabel("Grabando ejercicio", objectName="heading"))
        self.recording_details = QLabel(textFormat=Qt.TextFormat.PlainText)
        layout.addWidget(self.recording_details)
        card = QFrame(objectName="card")
        content = QVBoxLayout(card)
        content.setContentsMargins(20, 20, 20, 16)
        click_row = QHBoxLayout()
        self.metronome_status = QLabel()
        self.metronome_button = QPushButton()
        self.metronome_button.clicked.connect(lambda: self.metronome_requested.emit())
        click_row.addWidget(self.metronome_status, 1)
        click_row.addWidget(self.metronome_button)
        content.addLayout(click_row)
        self.keyboard = PianoKeyboard()
        self.keyboard.setMaximumHeight(210)
        content.addWidget(self.keyboard, 1)
        self.last_note = QLabel()
        content.addWidget(self.last_note)
        layout.addWidget(card)
        self.finish_recording_button = QPushButton("Terminar de grabar", objectName="start")
        self.finish_recording_button.clicked.connect(lambda: self.finish_recording_requested.emit())
        layout.addWidget(self.finish_recording_button, alignment=Qt.AlignmentFlag.AlignRight)
        layout.addStretch()
        self.pages.addWidget(self.recording_page)

    def _build_result_page(self):
        self.result_page = QWidget()
        layout = QVBoxLayout(self.result_page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        layout.addWidget(QLabel("Resultados", objectName="heading"))
        self.result_notice = QLabel(objectName="notice", wordWrap=True)
        layout.addWidget(self.result_notice)
        self.details = QTextEdit(readOnly=True)
        self.details.setAccessibleName("Comparación, tempo y recomendación")
        layout.addWidget(self.details, 1)
        footer = QHBoxLayout()
        self.with_click = QPushButton("Repetir con metrónomo")
        self.without_click = QPushButton("Repetir sin metrónomo")
        self.retry_take = QPushButton("Volver a grabar")
        self.change = QPushButton("Cambiar de ejercicio")
        self.finish = QPushButton("Terminar")
        self.with_click.clicked.connect(lambda: self.repeat_requested.emit(True))
        self.without_click.clicked.connect(lambda: self.repeat_requested.emit(False))
        self.retry_take.clicked.connect(self.retry_attempt)
        self.change.clicked.connect(self.change_exercise)
        self.finish.clicked.connect(lambda: self.finish_requested.emit())
        for button in (self.with_click, self.without_click, self.retry_take, self.change, self.finish):
            footer.addWidget(button)
        layout.addLayout(footer)
        self.pages.addWidget(self.result_page)

    def show_preparation(self):
        self.preparation_requested.emit()
        self.clear_notice()
        self.pages.setCurrentWidget(self.prepare_page)

    def change_exercise(self):
        self.exercise.setCurrentIndex(-1)
        self.show_preparation()

    def retry_attempt(self):
        self.show_preparation()
        if not self.source_available:
            self.connection_requested.emit()

    @property
    def recording(self) -> bool:
        return self.pages.currentWidget() is self.recording_page

    @property
    def reviewing(self) -> bool:
        return self.pages.currentWidget() is self.result_page

    def show_recording(self, settings: ExerciseSettings):
        self.recording_details.setText(
            f"{self.exercise.currentText()}  ·  Compases {settings.first_measure}–{settings.last_measure}"
            f"  ·  {settings.tempo_bpm:g} BPM"
        )
        self.last_note.setText("Última nota · —")
        self.set_metronome(settings.tempo_bpm, settings.metronome)
        self.pages.setCurrentWidget(self.recording_page)

    def set_metronome(self, bpm: float, active: bool):
        state = "activado" if active else "desactivado"
        self.metronome_status.setText(f"Metrónomo · {bpm:g} BPM · {state}")
        self.metronome_button.setText("Desactivar" if active else "Activar")

    def show_note(self, event: MidiEvent):
        message = event.message
        if self.recording and message.type == "note_on" and message.velocity > 0:
            self.last_note.setText(f"Última nota · {note_name(message.note)}")

    def show_analysis(self):
        self.pages.setCurrentWidget(self.result_page)
        self.result_notice.hide()
        self.details.setPlainText("Analizando la toma…")
        self.details.show()
        for button in (self.with_click, self.without_click, self.retry_take, self.change, self.finish):
            button.hide()

    def show_feedback(self, feedback: PracticeFeedback, settings: ExerciseSettings):
        has_result = feedback.current is not None
        if has_result:
            header, sections = exercise_feedback_sections(feedback, settings)
            caption = escape(f"{self.exercise.currentText()} · {header}")
            parts = [f"<p style='color:#4d685a'>{caption}</p>"]
            for title, rows in sections:
                parts.append(f"<h3 style='color:#183328'>{escape(title)}</h3>")
                parts.append(f"<p>{'<br>'.join(escape(row) for row in rows)}</p>")
            self.details.setHtml("".join(parts))
            self.result_notice.hide()
        else:
            self.details.clear()
            notice = feedback.notice or "No hay resultado para esta toma."
            self.result_notice.setText("\n\n".join((notice, *feedback.details)))
            self.result_notice.show()
        self.details.setVisible(has_result)
        self.with_click.setVisible(has_result)
        self.without_click.setVisible(has_result)
        self.retry_take.setVisible(not has_result)
        self.retry_take.setText("Volver a grabar" if self.source_available else
                                "Volver a comprobar conexión")
        self.change.show()
        self.finish.show()

    def load_exercise(self):
        self.reference = None
        self.clear_notice()
        selected = self.exercise.currentData()
        if selected is not None:
            path = Path(selected)
            try:
                midi, score = load_reference_midi(path)
            except (OSError, EOFError, ValueError, KeyError):
                self.show_notice("No se pudo abrir la referencia MIDI. Selecciona otro ejercicio.")
            else:
                self.reference = path, midi, score
                first = score.position(score.notes[0].tick).measure
                last = score.position(score.notes[-1].tick).measure
                self.first.setMaximum(last)
                self.first.setValue(first)
                self.last.setMaximum(last)
                self.last.setValue(min(first + 1, last))
                self.bpm.setValue(score.initial_bpm)
        available = self.reference is not None
        for field in (self.first, self.last, self.bpm, self.start_button):
            field.setEnabled(available)

    def set_source(self, connected: bool, demo: bool):
        self.source_available = connected or demo
        state = "Conectado" if connected else "Demo" if demo else "Desconectado"
        self.source.setText(f"Estado: {state}")
        if (connected or demo) and not self.retry_button.isHidden():
            self.clear_notice()

    def show_notice(self, text: str, *, retry: bool = False):
        self.notice.setText(text)
        self.notice.show()
        self.retry_button.setVisible(retry)

    def clear_notice(self):
        self.notice.hide()
        self.retry_button.hide()
