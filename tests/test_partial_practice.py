import json
import sqlite3
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import mido

from piano_twin.midi_notes import Meter, MusicalPosition, read_midi_notes
from practice_mate.analysis import MeasureTempo, NoteIssue, compare_performance
from practice_mate.feedback_text import CorrectionGroup, IssueCounts, correction_groups, issue_counts
from practice_mate.practice import PracticeTrainer
from practice_web.web_engine import run_request


UPPER = (64, 65, 67, 69, 67, 65, 64, 62)
LOWER = (48, 50, 52, 48, 47, 45, 50, 48)


def make_take(*parts):
    midi = mido.MidiFile(ticks_per_beat=480)
    for channel, pitches in parts:
        track = midi.add_track()
        previous = 0
        for beat, pitch in enumerate(pitches):
            if pitch is None:
                continue
            start = beat * 480
            track.append(mido.Message("note_on", channel=channel, note=pitch, time=start - previous))
            track.append(mido.Message("note_off", channel=channel, note=pitch, time=240))
            previous = start + 240
    return midi


class PartialPracticeTests(unittest.TestCase):
    def test_known_start_identifies_which_repeated_note_was_omitted(self):
        melody = (60, 60, 62, 64, 65, 67, 69, 71)
        reference = read_midi_notes(make_take((0, melody)))
        take = read_midi_notes(make_take((0, (None, *melody[1:]))))

        result = compare_performance(reference, take, start_offset_seconds=0)
        self.assertTrue(result.reliable)
        self.assertEqual([(issue.kind, issue.pitch, issue.position.beat) for issue in result.issues],
                         [("missing", 60, 1)])

    def test_wrong_pitch_and_omission_get_different_corrections(self):
        reference = make_take((0, (60, 62, 64, 65, 69, 71, 72, 74)))
        # Falta el Re del segundo pulso y en el cuarto se toca Sol en vez de Fa.
        take = make_take((0, (60, None, 64, 67, 69, 71, 72, 74)))
        with TemporaryDirectory() as folder:
            trainer = PracticeTrainer(Path(folder) / "history.sqlite3")
            result = trainer.evaluate(reference, take, start_offset_seconds=0)
            corrected = trainer.evaluate(reference, reference, start_offset_seconds=0)

        self.assertEqual(result.corrections, (
            CorrectionGroup(1, 2, ("Faltó Re de la octava 4. Toca esa nota.",)),
            CorrectionGroup(1, 4, ("Cambia Sol por Fa.",)),
        ))
        self.assertEqual(issue_counts(result.current.analysis.issues), IssueCounts(1, 1, 0, 0))
        self.assertEqual(corrected.corrections[-1].instructions, ("Esta vez tocaste Fa en lugar de Sol.",))

    def test_wrong_octave_and_ambiguous_chord_have_specific_corrections(self):
        position = MusicalPosition(1, 1)
        expected = NoteIssue("missing", position, 60, 0)
        octave = NoteIssue("extra", position, 72, None)
        self.assertEqual(list(correction_groups((expected, octave)))[0].instructions,
                         ("Cambia Do de la octava 5 por Do de la octava 4.",))

        another_extra = NoteIssue("extra", position, 67, None)
        self.assertEqual(list(correction_groups((expected, octave, another_extra)))[0].instructions,
                         ("Faltó Do de la octava 4. Toca esa nota.",
                          "Evita tocar Do de más.", "Evita tocar Sol de más."))
        self.assertEqual(issue_counts((expected, octave, another_extra)), IssueCounts(0, 1, 2, 0))

    def test_web_comparison_counts_one_wrong_note_instead_of_two_pitch_errors(self):
        melody = (60, 62, 64, 65, 69, 71, 72, 74)
        with TemporaryDirectory() as folder:
            workdir = Path(folder)
            make_take((0, melody)).save(workdir / "reference.mid")
            request = {
                "action": "capture", "exercise": {"first": 1, "last": 2, "tempo": 120, "metronome": False},
                "history": "test-notes", "source": "virtual", "interrupted": False, "startOffsetSeconds": 0,
                "duration": 4000,
            }
            for pitches in ((60, None, 64, *melody[3:]), (60, 66, 64, *melody[3:])):
                request["events"] = [event for index, pitch in enumerate(pitches) if pitch is not None
                                     for event in ([index * 500, [144, pitch, 64]],
                                                   [index * 500 + 200, [128, pitch, 0]])]
                feedback = json.loads(run_request(json.dumps(request), workdir=workdir))["feedback"]

            request["events"][0][0] = 190
            timing = json.loads(run_request(json.dumps(request), workdir=workdir))["feedback"]

        self.assertEqual(feedback["previous"]["counts"],
                         {"notes": 1, "wrong": 0, "missing": 1, "extra": 0, "rhythm": 0})
        self.assertEqual(feedback["current"]["counts"],
                         {"notes": 1, "wrong": 1, "missing": 0, "extra": 0, "rhythm": 0})
        self.assertEqual(feedback["corrections"][0]["instructions"],
                         ["Esto apareció en esta toma. Cambia Fa sostenido por Re."])
        self.assertIn("Tocaste Do después del clic. Pulsa esa tecla justo cuando suene el clic del pulso 1.",
                      timing["corrections"][0]["instructions"][0])
        self.assertIn("Pulsa esa tecla justo cuando suene el clic del pulso 1.",
                      timing["recommendation"]["reason"])

    def test_practice_gives_both_attempts_more_room_for_small_rhythm_variations(self):
        melody = (60, 62, 64, 65, 69, 71, 72, 74)
        reference = make_take((0, melody))
        take = make_take((0, (60, 62, 64, 65, 67, 71, 72, 74)))
        # Desplaza el comienzo del primer Do 125 ms y el del Re 190 ms.
        for index, ticks in ((0, 120), (2, 182)):
            take.tracks[0][index].time += ticks
            take.tracks[0][index + 1].time -= ticks
        with TemporaryDirectory() as folder:
            trainer = PracticeTrainer(Path(folder) / "history.sqlite3")
            previous = trainer.evaluate(reference, take, tolerance_ms=100, start_offset_seconds=0)
            feedback = trainer.evaluate(reference, take, start_offset_seconds=0)

        self.assertEqual(issue_counts(previous.current.analysis.issues), IssueCounts(1, 0, 0, 2))
        self.assertIsNotNone(feedback.previous)
        self.assertEqual(issue_counts(feedback.previous.analysis.issues), IssueCounts(1, 0, 0, 1))
        self.assertEqual(issue_counts(feedback.current.analysis.issues), IssueCounts(1, 0, 0, 1))
        self.assertEqual([issue.pitch for issue in feedback.current.analysis.issues if issue.kind == "late"], [62])

    def test_estimates_tempo_for_sparse_measures_and_lists_played_measures_only(self):
        melody = [None] * 17
        for index, pitch in ((0, 60), (4, 62), (8, 64), (9, 65), (10, 67), (16, 69)):
            melody[index] = pitch
        reference = read_midi_notes(make_take((0, melody)))
        result = compare_performance(reference, reference)
        self.assertEqual(result.tempos, (
            MeasureTempo(1, 120, 1, approximate=True),
            MeasureTempo(2, 120, 2, approximate=True),
            MeasureTempo(3, 120, 2),
            MeasureTempo(5, 120, 1, approximate=True),
        ))

        melody[12] = 76
        with_extra = compare_performance(reference, read_midi_notes(make_take((0, melody))))
        self.assertEqual(with_extra.tempos[3], MeasureTempo(4, 120, 1, approximate=True))

    def test_shows_single_recorded_chord_without_guessing_a_tempo(self):
        chord = read_midi_notes(make_take((0, (60,)), (0, (64,)), (0, (67,))))
        result = compare_performance(chord, chord)
        self.assertTrue(result.reliable)
        self.assertEqual(result.tempos, (MeasureTempo(1, None, 0),))

    def test_one_part_reports_its_omission_and_tracks_its_correction(self):
        reference = make_take((0, UPPER), (1, LOWER))
        with TemporaryDirectory() as folder:
            trainer = PracticeTrainer(Path(folder) / "history.sqlite3")
            incomplete = (*UPPER[:2], None, *UPPER[3:])
            first = trainer.evaluate(reference, make_take((0, incomplete))).current
            self.assertTrue(first.analysis.partial_scope)
            self.assertEqual([(issue.kind, issue.pitch) for issue in first.analysis.issues], [("missing", 67)])

            second = trainer.evaluate(reference, make_take((0, UPPER)))
            self.assertEqual(second.previous, first)
            self.assertEqual([change.status for change in second.changes], ["corrected"])

            lower = trainer.evaluate(reference, make_take((0, LOWER)))
            self.assertTrue(lower.current.analysis.partial_scope)
            self.assertIsNone(lower.previous)

            both = trainer.evaluate(reference, make_take((0, UPPER), (0, LOWER)))
            self.assertEqual(both.current.analysis.matched_notes, 16)
            self.assertFalse(both.current.analysis.partial_scope)
            self.assertIsNone(both.previous)

    def test_compares_with_an_attempt_saved_with_extra_presentation_details(self):
        reference = make_take((0, UPPER))
        take = make_take((0, UPPER), (0, (None, 64)))
        with TemporaryDirectory() as folder:
            path = Path(folder) / "history.sqlite3"
            trainer = PracticeTrainer(path)
            original = trainer.evaluate(reference, take).current

            with closing(sqlite3.connect(path)) as db, db:
                attempt_id, payload = db.execute("SELECT id, analysis FROM attempts").fetchone()
                analysis = json.loads(payload)
                analysis["issues"][0]["context"] = {"together": [65], "after": [67]}
                db.execute("UPDATE attempts SET analysis = ? WHERE id = ?", (json.dumps(analysis), attempt_id))

            repeated = trainer.evaluate(reference, take)
            self.assertEqual(repeated.previous, original)
            self.assertEqual(repeated.corrections[0].instructions, ("Evita tocar Mi de más.",))

    def test_single_channel_polyphony_accepts_a_recognizable_part(self):
        reference = read_midi_notes(make_take((0, UPPER), (0, LOWER)))
        take = read_midi_notes(make_take((0, UPPER)))
        result = compare_performance(reference, take)
        self.assertTrue(result.reliable)
        self.assertEqual(result.matched_notes, 8)
        self.assertTrue(result.partial_scope)

    def test_recognizes_two_supported_voices_without_the_accompaniment(self):
        voice = (64, None, 62, None, 60)
        octave = (52, None, 50, None, 48)
        reference = read_midi_notes(make_take((0, voice), (1, octave), (2, LOWER)))
        take = read_midi_notes(make_take((0, voice), (0, octave)))
        result = compare_performance(reference, take)
        self.assertTrue(result.reliable)
        self.assertEqual((result.matched_notes, result.reference_notes), (6, 6))
        self.assertTrue(result.partial_scope)

    def test_recognized_voices_keep_omissions_even_if_another_part_has_a_match(self):
        accompaniment = (74, 75, 76, 77, 78, 79, 80, 81)
        reference = make_take((0, UPPER), (1, LOWER), (2, accompaniment))
        complete = make_take((0, UPPER), (0, LOWER))
        incomplete = make_take((0, (*UPPER[:2], None, *UPPER[3:])),
                               (0, (None, *LOWER[1:-1], None)),
                               (0, (None, None, None, 77)))
        with TemporaryDirectory() as folder:
            trainer = PracticeTrainer(Path(folder) / "history.sqlite3")
            baseline = trainer.evaluate(reference, complete).current
            feedback = trainer.evaluate(reference, incomplete)
            self.assertEqual(feedback.previous, baseline)
            result = feedback.current.analysis
            self.assertEqual((result.reference_notes, result.matched_notes), (16, 13))
            self.assertCountEqual([issue.pitch for issue in result.issues if issue.kind == "missing"], [67, 48, 48])
            self.assertEqual([issue.pitch for issue in result.issues if issue.kind == "extra"], [77])
            self.assertFalse(any(issue.kind in ("early", "late") for issue in result.issues))
            self.assertTrue(any("Esta vez faltó Sol de la octava 4." in text
                                for group in feedback.corrections for text in group.instructions))

    def test_partial_analysis_accepts_forty_percent_with_enough_matches_across_the_piece(self):
        melody = (*UPPER, 64, 67, 69, 71)
        reference = read_midi_notes(make_take((0, melody), (1, (*LOWER, 48, 50, 52, 48))))
        take = read_midi_notes(make_take((0, melody), (0, (90,) * 12), (0, (91,) * 6)))
        result = compare_performance(reference, take)
        self.assertTrue(result.reliable)
        self.assertEqual((result.matched_notes, result.recorded_notes), (12, 30))
        self.assertTrue(result.partial_scope)

        with_more_extras = read_midi_notes(make_take((0, melody), (0, (90,) * 12), (0, (91,) * 7)))
        self.assertFalse(compare_performance(reference, with_more_extras).reliable)

    def test_chord_note_with_small_delay_keeps_its_pitch_and_actual_timing(self):
        reference = read_midi_notes(make_take((0, UPPER), (1, LOWER)))
        for delay, timing in ((-0.045, "early"), (0.045, "late")):
            with self.subTest(delay=delay):
                notes = [replace(note, start_seconds=note.start_seconds + delay)
                         if note.pitch == 52 else note for note in reference.notes]
                take = replace(reference, notes=tuple(sorted(notes, key=lambda note: note.start_seconds)))

                result = compare_performance(reference, take, tolerance_ms=35, start_offset_seconds=0)
                self.assertEqual(result.matched_notes, 16)
                issue, = result.issues
                self.assertEqual((issue.kind, issue.pitch), (timing, 52))
                self.assertAlmostEqual(issue.deviation_ms, delay * 1000)

    def test_a_nearby_wrong_pitch_is_still_counted_as_an_error(self):
        reference = read_midi_notes(make_take((0, UPPER), (1, LOWER)))
        notes = [replace(note, pitch=53, start_seconds=note.start_seconds + 0.045)
                 if note.pitch == 52 else note for note in reference.notes]
        take = replace(reference, notes=tuple(sorted(notes, key=lambda note: note.start_seconds)))

        result = compare_performance(reference, take)
        self.assertEqual(result.matched_notes, 15)
        self.assertEqual({(issue.kind, issue.pitch) for issue in result.issues},
                         {("missing", 52), ("extra", 53)})

    def test_unrelated_or_very_short_take_is_still_rejected(self):
        reference = read_midi_notes(make_take((0, UPPER), (1, LOWER)))
        for notes in ((72,) * 8, UPPER[:3]):
            with self.subTest(notes=notes):
                take = read_midi_notes(make_take((0, notes)))
                self.assertFalse(compare_performance(reference, take).reliable)

    def test_close_part_gets_a_concrete_hint_without_entering_the_comparison(self):
        melody = (60, 62, 64, 65, 67, 69, 71, 72, 74, 76, 77, 79)
        reference = make_take((0, melody), (1, (48,) * len(melody)))
        played = list(melody)
        for beat in (1, 4, 7, 9):
            played[beat] += 1

        with TemporaryDirectory() as folder:
            trainer = PracticeTrainer(Path(folder) / "history.sqlite3")
            feedback = trainer.evaluate(reference, make_take((0, played)))
            self.assertIsNone(feedback.current)
            self.assertIn("orientativo", feedback.notice)
            self.assertIn("8 de las 12", feedback.details[0])
            self.assertIn("compás 1", feedback.details[1])
            self.assertIn("cambiar Mi bemol por Re", feedback.details[1])
            corrected = trainer.evaluate(reference, make_take((0, melody)))
            self.assertIsNotNone(corrected.current)
            self.assertIsNone(corrected.previous)

    def test_suggests_later_end_for_a_take_that_matches_more_compases(self):
        longer = (*UPPER, 64, 67, 69, 71, 72, 71, 69, 67)
        reference = make_take((0, longer), (1, LOWER * 2))
        take = make_take((0, longer))

        with TemporaryDirectory() as folder:
            trainer = PracticeTrainer(Path(folder) / "history.sqlite3")
            feedback = trainer.evaluate(reference, take, last_measure=2)
            self.assertIsNone(feedback.current)
            self.assertEqual(feedback.suggested_last_measure, 4)
            self.assertIn("16 de las 16", feedback.details[0])

            accepted = trainer.evaluate(reference, take, last_measure=2, auto_expand=True)
            self.assertIsNotNone(accepted.current)
            self.assertIsNone(accepted.previous)
            self.assertEqual(accepted.evaluated_last_measure, 4)
            self.assertIsNone(accepted.suggested_last_measure)
            self.assertEqual(trainer.evaluate(reference, take, last_measure=4).previous, accepted.current)

            unrelated = trainer.evaluate(reference, make_take((0, (90,) * 16)), last_measure=2)
            self.assertIsNone(unrelated.suggested_last_measure)
            self.assertIsNone(unrelated.evaluated_last_measure)
            self.assertTrue(any("Notas registradas" in detail for detail in unrelated.details))
            self.assertTrue(any("Primera entrada de la referencia" in detail for detail in unrelated.details))

    def test_brief_repeated_opening_explains_that_the_take_is_too_short(self):
        reference = make_take((0, (62, 62, 62, 67, 69, 67, 65, 64)), (1, LOWER))
        take = make_take((0, (62, 62, 62, 65)))
        with TemporaryDirectory() as folder:
            trainer = PracticeTrainer(Path(folder) / "history.sqlite3")
            feedback = trainer.evaluate(reference, take, last_measure=2, auto_expand=True)
            self.assertIsNone(feedback.current)
            self.assertIn("toma es breve", feedback.notice)
            self.assertIn("4 notas", feedback.details[0])
            self.assertIn("Re4, Re4, Re4, Fa4", feedback.details[1])

    def test_corrections_group_by_measure_and_describe_what_to_do(self):
        issues = (
            NoteIssue("missing", MusicalPosition(2, 2.75), 70, 5),
            NoteIssue("extra", MusicalPosition(2, 2.77), 71, None),
            NoteIssue("extra", MusicalPosition(3, 3.13), 67, None),
            NoteIssue("late", MusicalPosition(4, 1), 65, 10, 160),
            NoteIssue("late", MusicalPosition(4, 2.5), 65, 12, 180),
        )
        self.assertEqual(list(correction_groups(issues, meters=(Meter(0, 1, 3, 4),))), [
            CorrectionGroup(2, None, ("Cambia Si por Si bemol.",)),
            CorrectionGroup(3, None, ("Evita tocar Sol de más.",)),
            CorrectionGroup(4, None, (
                "Tocaste Fa después del clic. Pulsa esa tecla justo cuando suene el clic del pulso 1.",
                "Tocaste Fa tarde. Pulsa esa tecla a mitad del pulso 2, entre ese clic y el siguiente.",
            )),
        ])

    def test_only_four_four_measures_group_corrections_by_whole_beats(self):
        meters = (Meter(0, 1, 4, 4), Meter(1920, 2, 3, 4))
        issues = (
            NoteIssue("missing", MusicalPosition(1, 2.95), 70, 5),
            NoteIssue("extra", MusicalPosition(1, 3.05), 71, None),
            NoteIssue("early", MusicalPosition(1, 4.75), 65, 8, -150),
            NoteIssue("late", MusicalPosition(2, 2.5), 65, 10, 170),
        )
        self.assertEqual(list(correction_groups(issues, meters=meters)), [
            CorrectionGroup(1, 2, ("Cambia Si por Si bemol.",)),
            CorrectionGroup(1, 4, (
                "Tocaste Fa antes de tiempo. Divide el pulso 4 en cuatro partes iguales. "
                "Pulsa esa tecla al empezar la cuarta parte.",
            )),
            CorrectionGroup(2, None, (
                "Tocaste Fa tarde. Pulsa esa tecla a mitad del pulso 2, entre ese clic y el siguiente.",
            )),
        ])

    def test_timing_cues_distinguish_octaves_and_follow_the_compound_meter_click(self):
        issues = (
            NoteIssue("late", MusicalPosition(3, 4), 64, 10, 160),
            NoteIssue("late", MusicalPosition(3, 4), 76, 11, 160),
            NoteIssue("late", MusicalPosition(3, 4), 76, 12, 160),
            NoteIssue("early", MusicalPosition(3, 6), 65, 13, -150),
        )
        self.assertEqual(list(correction_groups(issues, meters=(Meter(0, 1, 6, 8),))), [
            CorrectionGroup(3, None, (
                "Tocaste Mi de la octava 4 después del clic. Pulsa esa tecla justo cuando suene el clic del pulso 2.",
                "Tocaste Mi de la octava 5 después del clic. Pulsa esa tecla justo cuando suene el clic del pulso 2.",
                "Tocaste Fa antes de tiempo. Divide el pulso 2 en tres partes iguales. "
                "Pulsa esa tecla al empezar la tercera parte.",
            )),
        ])
