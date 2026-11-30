"""Ventana principal del gemelo digital."""

from pathlib import Path

import mido
from PySide6.QtCore import Qt, QTimer, Slot
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton,
    QVBoxLayout, QWidget,
)

from .keyboard import PianoKeyboard
from .midi import MIDI_ERRORS, MidiEvent, note_name
from .recording import save_recording
from .session import PianoSession


STYLE = """
QWidget#main { background: #0b141d; color: #eef4fa; }
QLabel { color: #eef4fa; font-size: 14px; }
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

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(12)
        title = QLabel("Gemelo digital de piano")
        title.setObjectName("title")
        layout.addWidget(title)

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
        layout.addWidget(take_panel)

        self.keyboard = PianoKeyboard()
        layout.addWidget(self.keyboard, 1)
        footer = QHBoxLayout()
        self.mode = QLabel()
        self.mode.setObjectName("mode")
        self.last_note = QLabel()
        self.last_note.setProperty("muted", True)
        self.last_note.setAlignment(Qt.AlignmentFlag.AlignRight)
        footer.addWidget(self.mode)
        footer.addWidget(self.last_note, 1)
        layout.addLayout(footer)

        self.refresh_button.clicked.connect(self.refresh_devices)
        self.connect_button.clicked.connect(self.toggle_device)
        self.demo_button.clicked.connect(self.toggle_demo)
        self.record_button.clicked.connect(self.toggle_recording)
        self.save_button.clicked.connect(self.save_take)
        self.play_button.clicked.connect(self.toggle_playback)
        self.open_button.clicked.connect(self.open_midi)
        self.reference_button.clicked.connect(self.load_reference)
        self.session.keys_changed.connect(self.keyboard.set_velocities)
        self.session.event_received.connect(self.show_note)
        self.session.recording_finished.connect(self.on_recording_finished)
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
            self.session.start_recording()
            self.take_status.setText("Grabando la interpretación…")
            self.update_take_controls()

    @Slot(object)
    def on_recording_finished(self, midi):
        if midi is not None:
            self.take = midi
            self.unsaved_take = True
            self.take_status.setText("Toma grabada. Puedes reproducirla o guardarla como MIDI.")
        else:
            self.take_status.setText("La grabación terminó sin eventos MIDI.")
        self.update_take_controls()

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
        reference_dir = Path(__file__).resolve().parents[1] / "referencias_midi"
        path, _ = QFileDialog.getOpenFileName(
            self, "Cargar referencia MIDI", str(reference_dir), "Archivo MIDI (*.mid *.midi)"
        )
        if not path:
            return

        try:
            midi = mido.MidiFile(path)
            if midi.type not in (0, 1) or midi.ticks_per_beat <= 0:
                raise ValueError("Usa un MIDI de tipo 0 o 1 con división por pulsos.")
            if not any(
                message.type == "note_on" and message.velocity > 0
                for track in midi.tracks
                for message in track
            ):
                raise ValueError("El archivo MIDI no contiene pulsaciones de notas.")
        except (OSError, EOFError, ValueError, KeyError) as error:
            QMessageBox.warning(self, "No se pudo cargar la referencia MIDI", str(error))
            return

        self.reference = midi
        self.reference_status.setText(f"Referencia: {Path(path).name}")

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
        self.update_take_controls()

    def update_take_controls(self):
        recording = self.session.recorder is not None
        playing = self.session.playback.active
        live = self.session.device is not None or self.demo_running
        self.record_button.setEnabled(live and not playing)
        self.record_button.setText("Detener grabación" if recording else "Grabar")
        self.save_button.setEnabled(self.take is not None and not recording)
        self.play_button.setEnabled(playing or (self.take is not None and not recording))
        self.play_button.setText("Detener reproducción" if playing else "Reproducir toma")
        self.open_button.setEnabled(not recording)
        self.reference_button.setEnabled(not recording)

    @Slot(object)
    def show_note(self, event: MidiEvent):
        message = event.message
        if message.type == "note_on" and message.velocity:
            self.last_note.setText(
                f"Última nota  {note_name(message.note)}  ·  "
                f"Velocidad MIDI  {message.velocity}/127"
            )

    def closeEvent(self, event: QCloseEvent):
        self.session.finish_recording()
        if not self.can_replace_take():
            event.ignore()
            return
        self.stop_source()
        super().closeEvent(event)
