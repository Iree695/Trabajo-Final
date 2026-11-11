"""Ventana principal del gemelo digital."""

from PySide6.QtCore import Qt, QTimer, Slot
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from .keyboard import PianoKeyboard
from .midi import MidiEvent, note_name
from .session import MIDI_ERRORS, PianoSession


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
        self.setWindowTitle("PracticeMate · Gemelo digital")
        self.setMinimumWidth(740)
        self.resize(1100, 460)
        self.session = PianoSession(self)
        self.demo_running = False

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
        self.session.keys_changed.connect(self.keyboard.set_velocities)
        self.session.event_received.connect(self.show_note)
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
        self.monitor.stop()
        self.last_note.clear()
        try:
            self.session.start_demo()
        except MIDI_ERRORS as error:
            self.update_controls(f"No se pudo cambiar a la demo. {error}")
            return
        self.demo_running = True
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
        self.devices.setEnabled(not connected and self.devices.count() > 0)
        self.connect_button.setEnabled(connected or self.devices.count() > 0)
        self.connect_button.setText("Desconectar" if connected else "Conectar")
        self.demo_button.setText("Detener demo" if self.demo_running else "Iniciar demo")
        if connected:
            self.mode.setText("MIDI en directo")
            default = f"Conectado a {self.session.device}"
        elif self.demo_running:
            self.mode.setText("Demo visual")
            default = "Secuencia de notas y acordes de ejemplo."
        else:
            self.mode.setText("En espera")
            default = ("Selecciona una entrada y pulsa Conectar." if self.devices.count()
                       else "Conecta el teclado por USB y pulsa Actualizar, o inicia la demo.")
        self.status.setText(detail or default)

    @Slot(object)
    def show_note(self, event: MidiEvent):
        message = event.message
        if message.type == "note_on" and message.velocity:
            self.last_note.setText(
                f"Última nota  {note_name(message.note)}  ·  "
                f"Velocidad MIDI  {message.velocity}/127"
            )

    def closeEvent(self, event: QCloseEvent):
        self.stop_source()
        super().closeEvent(event)
