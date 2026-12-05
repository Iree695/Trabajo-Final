"""Ventana principal del gemelo digital."""

from dataclasses import replace
from pathlib import Path

import mido
from PySide6.QtCore import QStandardPaths, QThreadPool, Qt, QTimer, Slot
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton,
    QVBoxLayout, QWidget,
)

from practice_mate.exercise import ExerciseEvaluation, ExerciseResult, ExerciseSettings, ExerciseSetup
from practice_mate.metronome import Metronome
from practice_mate.practice import PracticeFeedback, PracticeTrainer
from practice_mate.window import PracticeWindow

from .keyboard import FULL_RANGE, YAMAHA_RANGE, PianoKeyboard
from .midi import MIDI_ERRORS, MidiEvent, note_name
from .midi_notes import load_reference_midi, reference_fragment
from .recording import save_recording
from .session import PianoSession, RecordingCapture


STYLE = """
QWidget#main { background: #0b141d; color: #eef4fa; }
QDialog { background: #14222e; color: #eef4fa; }
QLabel { color: #eef4fa; font-size: 14px; }
QCheckBox { color: #eef4fa; font-size: 14px; }
QTextEdit {
    background: #0b141d; color: #eef4fa; border: 1px solid #405665;
    border-radius: 6px; font-size: 14px; padding: 6px;
}
QSpinBox, QDoubleSpinBox {
    background: #e4edf4; color: #14222e; border: 1px solid #405665;
    border-radius: 6px; font-size: 14px; padding: 6px;
}
QLabel#title { font-size: 32px; font-weight: bold; }
QLabel[muted="true"] { color: #a8bac8; }
QLabel#mode { color: #68ebbc; font-weight: bold; }
QFrame#panel { background: #14222e; border: 1px solid #283c4c; border-radius: 12px; }
QComboBox, QPushButton {
    background: #203340; border: 1px solid #405665; border-radius: 6px;
    color: #eef4fa; font-size: 14px; padding: 8px 12px;
}
QComboBox QAbstractItemView { background: #203340; color: #eef4fa; }
QPushButton:hover { background: #2d4859; }
QPushButton:disabled, QComboBox:disabled { color: #899ba8; }
QPushButton#demo { background: #6be8bd; border-color: #6be8bd; color: #092a23; font-weight: bold; }
QPushButton#demo:hover { background: #99f2d4; }
QPushButton:focus, QComboBox:focus { border: 1px solid #b0f7de; }
"""

REFERENCE_LIBRARY = Path(__file__).resolve().parents[1] / "referencias_midi"


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("main")
        self.setStyleSheet(STYLE)
        self.setWindowTitle("Gemelo digital de piano")
        self.setMinimumWidth(740)
        self.resize(1100, 460)
        self.session = PianoSession(self)
        self.demo_running = False
        self.take = None
        self.unsaved_take = False
        self.reference = None
        self.reference_path = None
        self.reference_score = None
        self.exercise = None
        self.practice_setup = None
        self.feedback = None
        self.evaluation = None
        self.metronome = None
        self.recording_metronome = False
        data_dir = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
        self.trainer = PracticeTrainer(Path(data_dir) / "intentos.sqlite3")
        self.result_dialog = ExerciseResult(self)
        self.result_dialog.apply_recommendation.connect(self.apply_exercise_recommendation)
        self.result_dialog.prepare_repeat.connect(self.prepare_exercise_repeat)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(12)
        header = QHBoxLayout()
        title = QLabel("Gemelo digital de piano")
        title.setObjectName("title")
        self.practice_button = QPushButton("PracticeMate")
        self.practice_button.setAccessibleDescription("Abre la configuración de un ejercicio.")
        header.addWidget(title, 1)
        header.addWidget(self.practice_button, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(header)

        panel = QFrame()
        panel.setObjectName("panel")
        controls = QVBoxLayout(panel)
        controls.setContentsMargins(14, 12, 14, 12)
        row = QHBoxLayout()
        self.devices = QComboBox()
        self.devices.setAccessibleName("Entrada MIDI")
        device_label = QLabel("Entrada MIDI")
        device_label.setBuddy(self.devices)
        self.refresh_button = QPushButton("Actualizar")
        self.connect_button = QPushButton("Conectar")
        self.demo_button = QPushButton("Iniciar demo")
        self.demo_button.setObjectName("demo")
        row.addWidget(device_label)
        row.addWidget(self.devices, 1)
        row.addWidget(self.refresh_button)
        row.addWidget(self.connect_button)
        row.addWidget(self.demo_button)
        controls.addLayout(row)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setProperty("muted", True)
        self.status.setWordWrap(True)
        controls.addWidget(self.status)
        layout.addWidget(panel)

        take_panel = QFrame()
        take_panel.setObjectName("panel")
        take_layout = QVBoxLayout(take_panel)
        take_layout.setContentsMargins(14, 12, 14, 12)
        take_row = QHBoxLayout()
        take_row.addWidget(QLabel("Sesión"))
        self.record_button = QPushButton("Grabar")
        self.save_button = QPushButton("Guardar MIDI")
        self.play_button = QPushButton("Reproducir toma")
        for button in (self.record_button, self.save_button, self.play_button):
            take_row.addWidget(button)
        take_row.addStretch()
        take_layout.addLayout(take_row)
        self.take_status = QLabel("Conecta una entrada MIDI o inicia la demo para grabar.")
        self.take_status.setProperty("muted", True)
        self.take_status.setTextFormat(Qt.TextFormat.PlainText)
        self.take_status.setWordWrap(True)
        take_layout.addWidget(self.take_status)

        midi_row = QHBoxLayout()
        self.open_button = QPushButton("Abrir MIDI")
        self.reference_button = QPushButton("Cargar referencia")
        midi_row.addWidget(self.open_button)
        midi_row.addWidget(self.reference_button)
        self.reference_status = QLabel("Sin referencia seleccionada.")
        self.reference_status.setProperty("muted", True)
        self.reference_status.setTextFormat(Qt.TextFormat.PlainText)
        self.reference_status.setWordWrap(True)
        midi_row.addWidget(self.reference_status, 1)
        take_layout.addLayout(midi_row)
        exercise_row = QHBoxLayout()
        self.exercise_button = QPushButton("Configurar ejercicio")
        self.preview_button = QPushButton("Escuchar fragmento")
        self.end_exercise_button = QPushButton("Salir del ejercicio")
        self.result_button = QPushButton("Ver resultado")
        self.exercise_status = QLabel("Modo libre")
        self.exercise_status.setProperty("muted", True)
        self.exercise_status.setWordWrap(True)
        for button in (self.exercise_button, self.preview_button,
                       self.end_exercise_button, self.result_button):
            exercise_row.addWidget(button)
        exercise_row.addStretch(1)
        take_layout.addLayout(exercise_row)
        take_layout.addWidget(self.exercise_status)
        layout.addWidget(take_panel)

        self.keyboard = PianoKeyboard()
        layout.addWidget(self.keyboard, 1)
        footer = QHBoxLayout()
        self.keyboard_view = QComboBox()
        self.keyboard_view.setAccessibleName("Rango de la maqueta del teclado")
        self.keyboard_view.addItem("Yamaha PSR-E343 · 61 teclas", YAMAHA_RANGE)
        self.keyboard_view.addItem("Teclado completo · 88 teclas", FULL_RANGE)
        self.keyboard_view.currentIndexChanged.connect(self.update_keyboard_view)
        self.mode = QLabel()
        self.mode.setObjectName("mode")
        self.last_note = QLabel()
        self.last_note.setProperty("muted", True)
        self.last_note.setAlignment(Qt.AlignmentFlag.AlignRight)
        footer.addWidget(self.mode)
        footer.addWidget(self.keyboard_view)
        footer.addWidget(self.last_note, 1)
        layout.addLayout(footer)

        self.practice_button.clicked.connect(self.open_practice_mate)
        self.refresh_button.clicked.connect(self.refresh_devices)
        self.connect_button.clicked.connect(self.toggle_device)
        self.demo_button.clicked.connect(self.toggle_demo)
        self.record_button.clicked.connect(self.toggle_recording)
        self.save_button.clicked.connect(self.save_take)
        self.play_button.clicked.connect(self.toggle_playback)
        self.open_button.clicked.connect(self.open_midi)
        self.reference_button.clicked.connect(self.load_reference)
        self.exercise_button.clicked.connect(self.configure_exercise)
        self.preview_button.clicked.connect(self.preview_exercise)
        self.end_exercise_button.clicked.connect(self.end_exercise)
        self.result_button.clicked.connect(self.show_exercise_result)
        self.session.keys_changed.connect(self.keyboard.set_velocities)
        self.session.event_received.connect(self.show_note)
        self.session.recording_captured.connect(self.on_recording_finished)
        self.session.recording_captured.connect(self.on_exercise_capture)
        self.session.playback_finished.connect(self.on_playback_finished)
        self.session.playback.audio_unavailable.connect(self.update_controls)
        self.monitor = QTimer(self, interval=2000)
        self.monitor.timeout.connect(self.refresh_devices)
        self.refresh_devices()

    @Slot()
    def refresh_devices(self):
        try:
            names = self.session.input.names()
        except MIDI_ERRORS as error:
            self.devices.clear()
            detail = f"No se pudieron listar las entradas MIDI. {error}"
            if self.session.device:
                self.stop_source(detail)
            else:
                self.update_controls(detail)
            return

        selected = self.session.device or self.devices.currentText()
        self.devices.clear()
        self.devices.addItems(names)
        if selected in names:
            self.devices.setCurrentText(selected)
        if self.session.device and self.session.device not in names:
            self.stop_source("Se perdió la conexión MIDI. Conecta el teclado y pulsa Actualizar.")
        else:
            self.update_controls()

    @Slot()
    def toggle_device(self):
        if self.session.device:
            self.stop_source()
            return
        name = self.devices.currentText()
        if not name:
            return
        if self.session.playback.active:
            self.take_status.setText("Reproducción detenida.")
        self.demo_running = False
        self.last_note.clear()
        try:
            self.session.connect_device(name)
        except MIDI_ERRORS as error:
            self.update_controls(f"No se pudo abrir la entrada MIDI. {error}")
            return
        self.monitor.start()
        self.update_controls()

    @Slot()
    def toggle_demo(self):
        if self.demo_running:
            self.stop_source()
            return
        if self.session.playback.active:
            self.take_status.setText("Reproducción detenida.")
        self.monitor.stop()
        self.last_note.clear()
        try:
            self.session.start_demo()
        except MIDI_ERRORS as error:
            self.update_controls(f"No se pudo cambiar a la demo. {error}")
            return
        self.demo_running = True
        self.update_controls()

    @Slot()
    def toggle_recording(self):
        if self.session.recorder is not None:
            midi = self.session.finish_recording()
            if midi is None:
                return
            if any(message.type == "note_on" and message.velocity > 0
                   for track in midi.tracks for message in track):
                self.play_midi(midi, "la última toma", keep_input=True)
            else:
                self.take_status.setText("La toma no contiene notas para escuchar.")
            return
        if self.can_replace_take() and (self.session.device or self.demo_running):
            self.start_recording()

    def start_recording(self):
        self.result_dialog.hide()
        self.session.start_recording()
        self.take_status.setText("Grabando la interpretación…")
        self.recording_metronome = False
        if self.exercise is not None and self.exercise.metronome:
            self.start_metronome()
        self.update_take_controls()

    def start_metronome(self):
        try:
            if self.metronome is None:
                self.metronome = Metronome(self)
                self.metronome.audio_unavailable.connect(self.show_metronome_warning)
            self.metronome.start(self.exercise.tempo_bpm)
            self.recording_metronome = True
        except OSError:
            self.show_metronome_warning()

    @Slot(object)
    def on_recording_finished(self, capture: RecordingCapture):
        if capture.midi is not None:
            self.take = capture.midi
            self.unsaved_take = True
        if capture.interrupted:
            self.take_status.setText("Grabación interrumpida. Puedes reproducirla o guardarla como MIDI."
                                     if capture.midi is not None
                                     else "Grabación interrumpida. No se registraron eventos MIDI.")
        elif capture.midi is not None:
            self.take_status.setText("Toma grabada. Puedes reproducirla o guardarla como MIDI.")
        else:
            self.take_status.setText("La grabación terminó sin eventos MIDI.")
        self.update_take_controls()

    @Slot()
    def show_metronome_warning(self):
        self.take_status.setText("Grabando la interpretación. El clic del metrónomo no está disponible.")

    @Slot(object)
    def on_exercise_capture(self, capture: RecordingCapture):
        if self.metronome is not None:
            self.metronome.stop()
        if self.exercise is None:
            return
        self.feedback = None
        self.result_dialog.hide()
        if self.practice_setup is not None and self.practice_setup.isVisible() and self.practice_setup.recording:
            self.practice_setup.show_analysis()
        settings = replace(self.exercise, metronome=self.recording_metronome)
        self.evaluation = ExerciseEvaluation(self.trainer, self.reference, capture, settings)
        self.evaluation.signals.finished.connect(self.on_exercise_feedback)
        QThreadPool.globalInstance().start(self.evaluation)
        self.update_take_controls()

    @Slot(object)
    def on_exercise_feedback(self, feedback: PracticeFeedback):
        self.evaluation = None
        self.feedback = feedback
        self.update_take_controls()
        setup = self.practice_setup
        if setup is not None and setup.isVisible() and setup.reviewing:
            setup.show_feedback(feedback, self.exercise)
        elif self.isVisible():
            self.show_exercise_result()

    @Slot()
    def save_take(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Guardar toma", "interpretacion.mid", "Archivo MIDI (*.mid *.midi)"
        )
        if not path:
            return False
        if Path(path).suffix.lower() not in (".mid", ".midi"):
            path += ".mid"
        try:
            save_recording(self.take, path)
        except (OSError, ValueError) as error:
            self.take_status.setText(f"No se pudo guardar la toma. {error}")
            return False
        self.unsaved_take = False
        self.take_status.setText(f"Toma guardada en {path}")
        return True

    def can_replace_take(self):
        if not self.unsaved_take:
            return True
        choice = QMessageBox.question(
            self, "Toma sin guardar", "¿Quieres guardar la última toma?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )
        if choice == QMessageBox.StandardButton.Save:
            return self.save_take()
        return choice == QMessageBox.StandardButton.Discard

    @Slot()
    def toggle_playback(self):
        if self.session.playback.active:
            self.session.stop_playback()
            self.last_note.clear()
            self.take_status.setText("Reproducción detenida.")
            self.update_controls()
        else:
            self.play_midi(self.take, "la última toma")

    @Slot()
    def open_midi(self):
        path, _ = QFileDialog.getOpenFileName(self, "Abrir MIDI", "", "Archivo MIDI (*.mid *.midi)")
        if path:
            try:
                midi = mido.MidiFile(path)
            except (OSError, EOFError, ValueError, KeyError) as error:
                self.take_status.setText(f"No se pudo abrir el archivo MIDI. {error}")
                return
            self.play_midi(midi, Path(path).name)

    @Slot()
    def load_reference(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Cargar referencia MIDI", str(REFERENCE_LIBRARY), "Archivo MIDI (*.mid *.midi)"
        )
        if not path:
            return

        try:
            midi, score = load_reference_midi(Path(path))
        except (OSError, EOFError, ValueError, KeyError) as error:
            QMessageBox.warning(self, "No se pudo cargar la referencia MIDI", str(error))
            return

        self.set_reference(Path(path), midi, score)
        self.end_exercise()

    def set_reference(self, path, midi, score):
        self.reference = midi
        self.reference_path = path
        self.reference_score = score
        self.reference_status.setText(f"Referencia: {path.name}")

    @Slot()
    def open_practice_mate(self):
        if self.practice_setup is not None:
            if self.practice_setup.isVisible():
                self.practice_setup.raise_()
                self.practice_setup.activateWindow()
                return
            self.practice_setup.deleteLater()
        setup = PracticeWindow(REFERENCE_LIBRARY, self.reference_path, self.exercise, self)
        self.practice_setup = setup
        setup.start_requested.connect(self.start_practice_attempt)
        setup.connection_requested.connect(self.retry_practice_connection)
        setup.finish_recording_requested.connect(self.toggle_recording)
        setup.metronome_requested.connect(self.toggle_practice_metronome)
        setup.repeat_requested.connect(self.repeat_practice_attempt)
        setup.preparation_requested.connect(self.stop_practice_playback)
        setup.finish_requested.connect(self.finish_practice)
        self.session.keys_changed.connect(setup.keyboard.set_velocities)
        self.session.event_received.connect(setup.show_note)
        setup.set_source(self.session.device is not None, self.demo_running)
        setup.show()

    @Slot()
    def retry_practice_connection(self):
        self.refresh_devices()
        if self.session.device is None and not self.demo_running:
            if self.devices.count() == 1 and self.session.recorder is None:
                self.toggle_device()
            if self.session.device is None:
                text = ("Selecciona el puerto MIDI en el Gemelo y pulsa Conectar."
                        if self.devices.count() > 1
                        else "Conecta y enciende el Yamaha para volver a grabar.")
                self.practice_setup.show_notice(text, retry=True)

    @Slot()
    def start_practice_attempt(self):
        setup = self.practice_setup
        if setup.reference is None:
            return
        if self.session.recorder is not None or self.session.playback.active or self.evaluation is not None:
            setup.show_notice("Termina la toma o la reproducción activa y vuelve a intentarlo.")
            return
        path, midi, score = setup.reference
        first, last = setup.first.value(), setup.last.value()
        start, end = score.measure_start(first), score.measure_start(last + 1)
        if not any(start <= note.tick < end for note in score.notes):
            setup.show_notice("Elige compases que contengan notas.")
            return
        if self.session.device is None and not self.demo_running:
            setup.show_notice("El piano está desconectado.", retry=True)
            return
        if not self.can_replace_take():
            return
        metronome = self.exercise.metronome if path == self.reference_path and self.exercise else False
        self.set_reference(path, midi, score)
        self.set_exercise(ExerciseSettings(first, last, setup.bpm.value(), metronome))
        setup.keyboard.set_velocities(self.session.piano.velocities())
        self.start_recording()
        setup.show_recording(replace(self.exercise, metronome=bool(self.metronome and self.metronome.active)))

    @Slot()
    def toggle_practice_metronome(self):
        if self.session.recorder is None or self.exercise is None:
            return
        if self.metronome is not None and self.metronome.active:
            self.metronome.stop()
        else:
            self.start_metronome()
        self.practice_setup.set_metronome(self.exercise.tempo_bpm,
                                          bool(self.metronome and self.metronome.active))

    @Slot(bool)
    def repeat_practice_attempt(self, metronome: bool):
        self.prepare_exercise_repeat(metronome)
        self.practice_setup.show_preparation()
        self.start_practice_attempt()

    @Slot()
    def stop_practice_playback(self):
        if self.session.playback.active:
            self.toggle_playback()

    @Slot()
    def finish_practice(self):
        self.end_exercise()
        self.practice_setup.close()

    @Slot()
    def configure_exercise(self):
        score = self.reference_score
        if score is None:
            return
        max_measure = score.position(score.notes[-1].tick).measure
        first = score.position(score.notes[0].tick).measure
        settings = self.exercise or ExerciseSettings(first, min(first + 1, max_measure),
                                                     score.initial_bpm)
        dialog = ExerciseSetup(settings, max_measure, self)
        if dialog.exec():
            settings = dialog.settings()
            start = score.measure_start(settings.first_measure)
            end = score.measure_start(settings.last_measure + 1)
            if not any(start <= note.tick < end for note in score.notes):
                QMessageBox.warning(self, "Fragmento vacío", "Elige compases que contengan notas.")
                return
            self.set_exercise(settings)

    def set_exercise(self, settings: ExerciseSettings | None):
        self.exercise = settings
        self.feedback = None
        self.result_dialog.hide()
        self.update_take_controls()

    @Slot()
    def end_exercise(self):
        self.set_exercise(None)

    @Slot()
    def preview_exercise(self):
        exercise = self.exercise
        if exercise is not None:
            midi = reference_fragment(self.reference_score, exercise.first_measure,
                                      exercise.last_measure, exercise.tempo_bpm)
            self.play_midi(midi, "el fragmento de referencia", keep_input=True)

    @Slot()
    def show_exercise_result(self):
        if self.feedback is not None and self.exercise is not None:
            self.result_dialog.show_feedback(self.feedback, self.exercise)

    @Slot()
    def apply_exercise_recommendation(self):
        advice = self.feedback.recommendation if self.feedback is not None else None
        if advice is not None:
            self.set_exercise(ExerciseSettings(advice.first_measure, advice.last_measure,
                                              advice.tempo_bpm, advice.use_metronome))

    @Slot(bool)
    def prepare_exercise_repeat(self, metronome: bool):
        if self.exercise is not None:
            self.set_exercise(replace(self.exercise, metronome=metronome))

    def play_midi(self, midi, label, *, keep_input=False):
        if not keep_input:
            self.monitor.stop()
        self.demo_running = False
        self.last_note.clear()
        try:
            self.session.start_playback(midi, keep_input=keep_input)
        except MIDI_ERRORS as error:
            self.take_status.setText(f"No se pudo reproducir el MIDI. {error}")
        else:
            self.take_status.setText(f"Reproduciendo {label}")
        self.update_controls()

    @Slot()
    def on_playback_finished(self):
        self.take_status.setText("Reproducción terminada.")
        self.update_controls()

    def stop_source(self, detail=None):
        self.monitor.stop()
        self.demo_running = False
        self.last_note.clear()
        try:
            self.session.stop()
        except MIDI_ERRORS as error:
            detail = f"Se produjo un error al cerrar el puerto MIDI. {error}"
        self.update_controls(detail)

    def update_controls(self, detail=None):
        connected = self.session.device is not None
        playing = self.session.playback.active
        self.devices.setEnabled(not connected and self.devices.count() > 0)
        self.connect_button.setEnabled(connected or self.devices.count() > 0)
        self.connect_button.setText("Desconectar" if connected else "Conectar")
        self.demo_button.setText("Detener demo" if self.demo_running else "Iniciar demo")
        if playing:
            self.mode.setText("Reproducción MIDI")
            default = (
                "El sonido y las teclas siguen la toma MIDI."
                if self.session.playback.audio_active
                else "Sintetizador MIDI no disponible. La toma se reproduce en el teclado virtual."
            )
        elif connected:
            self.mode.setText("Modo libre · MIDI en directo")
            default = f"Conectado a {self.session.device}"
        elif self.demo_running:
            self.mode.setText("Demo")
            default = "Secuencia de notas y acordes de ejemplo."
        else:
            self.mode.setText("En espera")
            default = ("Selecciona una entrada y pulsa Conectar." if self.devices.count()
                       else "Conecta el teclado por USB y pulsa Actualizar, o inicia la demo.")
        self.status.setText(detail or default)
        if self.practice_setup is not None:
            self.practice_setup.set_source(connected, self.demo_running)
        self.update_take_controls()

    def update_take_controls(self):
        recording = self.session.recorder is not None
        playing = self.session.playback.active
        live = self.session.device is not None or self.demo_running
        busy = self.evaluation is not None
        exercise = self.exercise
        self.record_button.setEnabled(live and not playing and not busy)
        self.record_button.setText("Detener grabación" if recording else "Grabar")
        self.save_button.setEnabled(self.take is not None and not recording)
        self.play_button.setEnabled(playing or (self.take is not None and not recording))
        self.play_button.setText("Detener reproducción" if playing else "Reproducir toma")
        self.open_button.setEnabled(not recording)
        editable = not recording and not busy
        self.practice_button.setEnabled(editable)
        self.reference_button.setEnabled(editable)
        self.exercise_button.setEnabled(editable and self.reference is not None)
        self.preview_button.setEnabled(editable and exercise is not None and not playing)
        self.end_exercise_button.setEnabled(editable and exercise is not None)
        self.result_button.setEnabled(editable and self.feedback is not None)
        if busy:
            self.exercise_status.setText("Analizando la toma…")
        elif exercise is not None:
            click = "con metrónomo" if exercise.metronome else "sin metrónomo"
            self.exercise_status.setText(
                f"Compases {exercise.first_measure}–{exercise.last_measure} "
                f"· {exercise.tempo_bpm:g} BPM · {click}"
            )
        else:
            self.exercise_status.setText("Modo libre")

    @Slot(object)
    def show_note(self, event: MidiEvent):
        message = event.message
        if message.type == "note_on" and message.velocity:
            self.last_note.setText(
                f"Última nota  {note_name(message.note)}  ·  "
                f"Velocidad MIDI  {message.velocity}/127"
            )

    @Slot(int)
    def update_keyboard_view(self, _index: int):
        self.keyboard.set_note_range(*self.keyboard_view.currentData())

    def closeEvent(self, event: QCloseEvent):
        self.session.finish_recording(interrupted=True)
        if not self.can_replace_take():
            event.ignore()
            return
        self.stop_source()
        if self.practice_setup is not None:
            self.practice_setup.close()
        super().closeEvent(event)
