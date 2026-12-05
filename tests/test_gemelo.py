import json
import os
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import mido

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QElapsedTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from piano_twin.keyboard import FULL_RANGE, YAMAHA_RANGE, PianoKeyboard
from piano_twin.midi import MidiEvent
from piano_twin.midi_notes import read_midi_notes, reference_fragment
from piano_twin.validation import validate
from piano_twin.window import MainWindow
from practice_mate.analysis import compare_performance
from practice_mate.practice import PracticeTrainer


REFERENCE = Path(__file__).resolve().parent / "fixtures" / "Ejercicio_de_validacion.mid"
NOTES = (60, 62, 64, 65, 67, 65, 62, 60)


def synthetic_take(*, omit=None, second_interval=0.6, notes=NOTES):
    midi = mido.MidiFile(type=0, ticks_per_beat=1_000)
    track = midi.add_track()
    track.append(mido.MetaMessage("set_tempo", tempo=1_000_000))
    previous_end = 0
    for index, note in enumerate(notes):
        if index == omit:
            continue
        at = index * 0.6 if index < 4 else 2.4 + (index - 4) * second_interval
        tick = round(at * 1_000)
        track.append(mido.Message("note_on", note=note, velocity=76, time=tick - previous_end))
        track.append(mido.Message("note_off", note=note, time=120))
        previous_end = tick + 120
    return midi


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.reference = mido.MidiFile(REFERENCE)

    def test_identifies_missing_note_and_correction(self):
        with TemporaryDirectory() as folder:
            trainer = PracticeTrainer(Path(folder) / "history.sqlite3")
            first = trainer.evaluate(self.reference, synthetic_take(omit=2))
            result = first.current.analysis
            self.assertEqual((result.matched_notes, result.reference_notes), (7, 8))
            issue, = result.issues
            self.assertEqual((issue.kind, issue.pitch, issue.position.measure, issue.position.beat),
                             ("missing", 64, 1, 3))
            self.assertEqual(first.recommendation.first_measure, 1)
            second = trainer.evaluate(self.reference, synthetic_take(), metronome_enabled=True)
            self.assertEqual(second.previous, first.current)
            self.assertEqual(second.current.analysis.issues, ())
            self.assertEqual([change.status for change in second.changes], ["corrected"])
            different_tempo = trainer.evaluate(self.reference, synthetic_take(), target_bpm=120)
            self.assertIsNone(different_tempo.previous)

    def test_estimates_tempo_and_rejects_unrelated_passage(self):
        score = read_midi_notes(self.reference)
        result = compare_performance(score, read_midi_notes(synthetic_take(second_interval=0.48)))
        self.assertTrue(result.reliable)
        self.assertEqual([(tempo.measure, round(tempo.bpm)) for tempo in result.tempos],
                         [(1, 100), (2, 125)])
        unrelated = compare_performance(score, read_midi_notes(synthetic_take(notes=(72,) * 8)))
        self.assertFalse(unrelated.reliable)

    def test_old_history_schema_can_still_be_used(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "history.sqlite3"
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE attempts (id INTEGER PRIMARY KEY, exercise_key TEXT,"
                           "recorded_at TEXT, metronome INTEGER, analysis TEXT)")
            trainer = PracticeTrainer(path)
            self.assertIsNotNone(trainer.evaluate(self.reference, synthetic_take()).current)

    def test_reference_preview_keeps_pitches_and_target_tempo(self):
        score = read_midi_notes(self.reference)
        excerpt = read_midi_notes(reference_fragment(score, 2, 2, 120))
        self.assertEqual(tuple(note.pitch for note in excerpt.notes), NOTES[4:])
        self.assertAlmostEqual(excerpt.initial_bpm, 120)
        self.assertEqual([note.start_seconds for note in excerpt.notes], [0, 0.5, 1.0, 1.5])

    def test_validation_reports_recall_with_declared_annotations(self):
        with TemporaryDirectory() as folder:
            folder = Path(folder)
            synthetic_take(omit=2).save(folder / "validation.mid")
            manifest = folder / "annotations.json"
            manifest.write_text(json.dumps({
                "reference": str(REFERENCE),
                "first_measure": 1,
                "last_measure": 2,
                "tempo_bpm": 100,
                "takes": [{
                    "file": "validation.mid", "split": "validation", "reliable": True,
                    "issues": [{"kind": "missing", "measure": 1, "pitch": 64},
                               {"kind": "late", "measure": 2, "pitch": 60}],
                    "tempo_by_measure": {"2": 100},
                }],
            }), encoding="utf-8")
            result = validate(manifest, "validation", 100)
            self.assertEqual((result["true_positives"], result["false_negatives"]), (1, 1))
            self.assertEqual((result["precision"], result["recall"]), (1.0, 0.5))
            self.assertAlmostEqual(result["tempo_mae_bpm"], 0)


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.folder = TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.window = MainWindow()
        self.window.trainer = PracticeTrainer(Path(self.folder.name) / "history.sqlite3")
        self.window.show()
        self.addCleanup(self._close_window)
        self.window.session.device = "Yamaha simulado para pruebas"
        self.window.update_controls()
        with patch("piano_twin.window.QFileDialog.getOpenFileName",
                   return_value=(str(REFERENCE), "")):
            self.window.reference_button.click()
        with patch("piano_twin.window.ExerciseSetup.exec",
                   return_value=QDialog.DialogCode.Accepted):
            self.window.exercise_button.click()
        self.assertIsNotNone(self.window.exercise)

    def _close_window(self):
        self.window.unsaved_take = False
        self.window.close()

    def _finish_attempt(self, midi, *, interrupted=False):
        window = self.window
        session = window.session
        with patch("piano_twin.window.QMessageBox.question",
                   return_value=QMessageBox.StandardButton.Discard):
            window.record_button.click()
        self._feed_take(midi)
        if interrupted:
            window.stop_source()
        else:
            with patch.object(session.playback, "_open_audio"):
                window.record_button.click()
            self.assertTrue(session.playback.active)
            self.assertTrue(session.device)
            window.play_button.click()
        self._wait_for_feedback()

    def _feed_take(self, midi):
        session = self.window.session
        recorder = session.recorder
        self.assertIsNotNone(recorder)
        seconds = 0.0
        for message in midi:
            seconds += message.time
            if not message.is_meta:
                event = MidiEvent(recorder.started_ns + round(seconds * 1e9),
                                  MidiEvent.capture(message.copy(time=0)).message)
                session._accept_input(session.generation, event)

    def _wait_for_feedback(self):
        window = self.window
        timer = QElapsedTimer()
        timer.start()
        while window.evaluation is not None and timer.elapsed() < 4_000:
            QTest.qWait(10)
        self.assertIsNotNone(window.feedback)

    def test_real_ui_routes_recording_history_and_recommendation(self):
        self._finish_attempt(synthetic_take(omit=2))
        dialog = self.window.result_dialog
        self.assertIn("Compás 1", dialog.details.toPlainText())
        self.assertIn("Pulso 3. Faltó Mi de la octava 4.", dialog.details.toPlainText())
        self.assertTrue(dialog.apply_button.isEnabled())
        dialog.without_click.click()
        self._finish_attempt(synthetic_take())
        self.assertIn("1 → 0", dialog.details.toPlainText())
        self.assertIn("Esta vez sí tocaste Mi.", dialog.details.toPlainText())
        with closing(sqlite3.connect(self.window.trainer.history_path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM attempts JOIN captures "
                                        "ON attempts.capture_id = captures.id").fetchone()[0], 2)

    def test_interrupted_capture_archived_but_not_compared(self):
        self._finish_attempt(synthetic_take(), interrupted=True)
        self.assertIn("Grabación interrumpida", self.window.take_status.text())
        self.assertTrue(self.window.save_button.isEnabled())
        self.assertIn("interrumpió", self.window.feedback.notice)
        self.assertFalse(self.window.result_dialog.apply_button.isEnabled())
        with closing(sqlite3.connect(self.window.trainer.history_path)) as db:
            quality, consistency = db.execute("SELECT quality, consistency FROM captures").fetchone()
            self.assertEqual((quality, consistency), ("interrumpida", "con_notas"))
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master "
                                         "WHERE name = 'attempts'").fetchone())

    def test_practice_retry_stops_playback_of_unrecognized_take(self):
        window = self.window
        window.practice_button.click()
        practice = window.practice_setup
        practice.start_button.click()
        self._feed_take(synthetic_take(notes=(72,) * 8))
        with patch.object(window.session.playback, "_open_audio"):
            practice.finish_recording_button.click()
        self._wait_for_feedback()
        self.assertTrue(window.session.playback.active)
        self.assertIn("Se necesitan más coincidencias", practice.result_notice.text())

        practice.retry_take.click()
        self.assertFalse(window.session.playback.active)
        self.assertEqual(practice.exercise.currentData(), str(REFERENCE))
        with patch("piano_twin.window.QMessageBox.question",
                   return_value=QMessageBox.StandardButton.Discard):
            practice.start_button.click()
        self.assertTrue(practice.recording)

        window.stop_source()
        self._wait_for_feedback()

    def test_yamaha_profile_and_full_keyboard(self):
        keyboard = self.window.keyboard
        self.assertIsInstance(keyboard, PianoKeyboard)
        self.assertEqual((keyboard.white_notes[0], keyboard.white_notes[-1]), YAMAHA_RANGE)
        self.assertEqual(len(keyboard.white_notes), 36)
        self.window.keyboard_view.setCurrentIndex(1)
        self.assertEqual((keyboard.white_notes[0], keyboard.white_notes[-1]), FULL_RANGE)
        self.assertEqual(len(keyboard.white_notes), 52)


if __name__ == "__main__":
    unittest.main()
