"""Regressionen des öffentlichen Offline-Kurses über den Qt-Einstieg."""
import json
import datetime as dt
from typing import Any
import os
from pathlib import Path
import tempfile
from time import monotonic
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from learning_studio.assessment import decide, route, due_for_review
from learning_studio.curriculum import load_curriculum
from learning_studio.courses import Exercise
from learning_studio.languages import Command
from learning_studio.storage import Progress
from learning_studio.desktop import LearningWindow
from studio import Studio

APP = QApplication.instance() or QApplication([])
COURSE = load_curriculum()

def run(window, source, stop=False):
    window.editor.setPlainText(source)
    window.run_button.click()
    if stop:
        window.stop_button.click()
    deadline = monotonic() + 15
    while window.running:
        APP.processEvents()
        if monotonic() >= deadline:
            raise AssertionError("Desktop-Runner hängt")
    return window.log.toPlainText()


def verify_routing(mods: list[dict[str, Any]]) -> int:
    tests = [
        (("NEW", "placement", True, "PASS", True, False), "PLACED"),
        (("NEW", "placement", True, "FAIL", True, False), "REVIEW"),
        (("NEW", "placement", False, "PASS", True, False), "REVIEW"),
        (("NEW", "placement", False, "FAIL", True, False), "REVIEW"),
        (("NEW", "placement", None, "NONE", True, False), "NEW"),
        (("NEW", "placement", None, "PASS", True, False), "REVIEW"),
        (("NEW", "placement", True, "CANCELLED", True, False), "REVIEW"),
        (("NEW", "placement", None, "UNAVAILABLE", True, False), "NEW"),
        (("NEW", "placement", True, "PASS", True, True), "REVIEW"),
        (("NEW", "placement", True, "PASS", False, False), "REVIEW"),
        (("MASTERED", "review", None, "CANCELLED", True, False), "MASTERED"),
        (("PLACED", "review", True, "UNAVAILABLE", True, False), "PLACED"),
        (("PLACED", "review", True, "FAIL", True, False), "REVIEW"),
        (("REVIEW", "review", True, "PASS", True, False), "MASTERED"),
        (("LEARNING", "checkpoint", True, "PASS", True, False), "MASTERED"),
        (("NEW", "practice", True, "PASS", True, False), "LEARNING"),
        (("MASTERED", "practice", True, "PASS", True, False), "MASTERED"),
        (("MANUAL_SKIP", "practice", True, "PASS", True, False), "MANUAL_SKIP"),
    ]
    for inputs, expected in tests:
        assert decide(*inputs) == expected, inputs
    ids = [m["id"] for m in mods]
    assert route(mods, {}) == ids[0]
    assert route(mods, {ids[0]:"PLACED"}) == ids[1]
    assert route(mods, {ids[0]:"MANUAL_SKIP", ids[1]:"MASTERED"}) == ids[0]
    assert route(mods, {k:"MASTERED" for k in ids}) is None
    d=dt.date(2026,1,1)
    assert not due_for_review("PLACED",d,d+dt.timedelta(days=6))
    assert due_for_review("PLACED",d,d+dt.timedelta(days=7))
    assert not due_for_review("MASTERED",d,d+dt.timedelta(days=29))
    assert due_for_review("MASTERED",d,d+dt.timedelta(days=30))
    assert not due_for_review("MANUAL_SKIP",d,d+dt.timedelta(days=365))
    return len(tests)+9

class LearningTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.progress = Progress(Path(self.temp.name) / "progress.sqlite")
        self.windows = []

    def tearDown(self):
        for window in self.windows:
            window.close()
        self.progress.db.close()
        self.temp.cleanup()

    def studio(self, exercise):
        window = Studio(self.progress, exercise)
        self.windows.append(window)
        return window

    def learning_window(self):
        window = LearningWindow(self.progress, COURSE)
        self.windows.append(window)
        return window

    def test_all_reference_solutions_and_examples_in_desktop_runner(self):
        self.assertEqual(len(COURSE.modules), 12)
        count = 0
        window = self.studio(COURSE.exercise(COURSE.modules[0]["exercises"][0]))
        for module in COURSE.modules:
            for lesson in module["lessons"]:
                exercise = COURSE.example(lesson)
                window.set_exercise(exercise)
                result = run(window, exercise.starter)
                self.assertIn("Aufgabe abgeschlossen", result, lesson["id"])
            for raw in module["exercises"]:
                exercise = COURSE.exercise(raw)
                window.set_exercise(exercise)
                result = run(window, raw["reference_solution"])
                self.assertIn("Aufgabe abgeschlossen", result, exercise.id + "\n" + result)
                count += len(exercise.cases)
        self.assertEqual(count, 164)

    def test_placement_is_fresh_and_routes_to_next_module(self):
        window = self.learning_window()
        window.begin_button.isEnabled()
        window.assessment_button.click()
        module = COURSE.modules[0]
        self.assertEqual(window.studio.exercise.role, "placement")
        window.answers.setCurrentIndex(module["placement_question"]["correct"] + 1)
        raw = next(item for item in module["exercises"] if item["role"] == "placement")
        run(window.studio, raw["reference_solution"])
        self.assertEqual(self.progress.state(COURSE, module["id"]), "PLACED")
        self.assertNotIn("Erwartet:", window.studio.log.toPlainText())
        window.recommend_button.click()
        self.assertEqual(window.module["id"], COURSE.modules[1]["id"])
        self.assertEqual(window.studio.exercise.role, "placement")

    def test_resume_selects_unfinished_practice_then_checkpoint(self):
        window = self.learning_window()
        window.begin_button.click()
        practice = [item for item in COURSE.modules[0]["exercises"] if item["role"] == "practice"]
        self.progress.complete(practice[0]["id"], COURSE.version)
        self.progress.save("# Grüße", practice[0]["id"])
        window.open_page("dashboard")
        window.resume_button.click()
        self.assertEqual(window.studio.exercise.id, practice[1]["id"])
        restarted = self.learning_window()
        restarted.resume_button.click()
        self.assertEqual(restarted.studio.exercise.id, practice[1]["id"])
        self.assertEqual(self.progress.draft(practice[0]["id"]), "# Grüße")
        for item in practice:
            self.progress.complete(item["id"], COURSE.version)
        restarted.recommend_button.click()
        self.assertEqual(restarted.studio.exercise.role, "checkpoint")
        self.assertNotEqual(self.progress.state(COURSE, COURSE.modules[0]["id"]), "MASTERED")

    def test_hints_and_retries_do_not_create_independent_evidence(self):
        window = self.learning_window()
        window.begin_button.click()
        window.roles.setCurrentIndex(window.roles.findData("checkpoint"))
        self.assertEqual(window.question["id"], window.module["retest_question"]["id"])
        window.answers.setCurrentIndex(window.question["correct"] + 1)
        window.hint_button.click()
        run(window.studio, window.studio.exercise.solution)
        self.assertEqual(self.progress.state(COURSE, window.module["id"]), "REVIEW")
        run(window.studio, window.studio.exercise.solution)
        self.assertEqual(self.progress.state(COURSE, window.module["id"]), "REVIEW")

    def test_checkpoint_and_cancel_preserve_previous_evidence(self):
        window = self.learning_window()
        window.begin_button.click()
        window.roles.setCurrentIndex(window.roles.findData("checkpoint"))
        window.answers.setCurrentIndex(window.question["correct"] + 1)
        run(window.studio, window.studio.exercise.solution)
        module_id = window.module["id"]
        self.assertEqual(self.progress.state(COURSE, module_id), "MASTERED")
        window.roles.setCurrentIndex(window.roles.findData("review"))
        window.answers.setCurrentIndex(window.question["correct"] + 1)
        run(window.studio, window.studio.exercise.solution + "\nwhile True: pass", stop=True)
        self.assertEqual(self.progress.state(COURSE, module_id), "MASTERED")
        outcome = self.progress.db.execute("SELECT outcome FROM learning_attempt ORDER BY rowid DESC LIMIT 1").fetchone()[0]
        self.assertEqual(outcome, "CANCELLED")

    def test_exact_output_and_didactic_structure(self):
        exercise = Exercise("test.exact", "python", "Test", "Test", (("", "1\n"),),
                            comparison="exact-lines-lf",
                            structural_requirements=({"kind": "call-name", "name": "print"},))
        window = self.studio(exercise)
        self.assertNotIn("Aufgabe abgeschlossen", run(window, "print(1, end='')"))
        self.assertNotIn("Aufgabe abgeschlossen", run(window, "x = 1"))
        self.assertIn("Aufgabe abgeschlossen", run(window, "print(1)"))

    def test_start_failure_is_unavailable(self):
        window = self.studio(COURSE.exercise(COURSE.modules[0]["exercises"][0]))
        outcomes = []
        window.graded.connect(outcomes.append)
        with patch("learning_studio.languages.PythonLanguage.prepare",
                   return_value=Command("gitdone-no-such-runtime", ())):
            run(window, "print('Hallo')\nprint('Start')")
        self.assertEqual(outcomes, ["UNAVAILABLE"])
        self.assertTrue(window.run_button.isEnabled())

    def test_drafts_and_evidence_survive_restart(self):
        window = self.learning_window()
        window.begin_button.click()
        first_id = window.studio.exercise.id
        window.studio.editor.setPlainText("# erster Entwurf")
        window.tasks.setCurrentIndex(1)
        window.studio.editor.setPlainText("# zweiter Entwurf")
        window.tasks.setCurrentIndex(0)
        self.assertEqual(window.studio.editor.toPlainText(), "# erster Entwurf")
        window.skip_button.click()
        window.close()
        reopened = Progress(Path(self.temp.name) / "progress.sqlite")
        self.assertEqual(reopened.draft(first_id), "# erster Entwurf")
        self.assertEqual(reopened.state(COURSE, COURSE.modules[0]["id"]), "MANUAL_SKIP")
        self.assertFalse(reopened.passed(COURSE.modules[1]["exercises"][0]["id"]))
        reopened.db.close()

    def test_routing_contract(self):
        self.assertEqual(verify_routing(list(COURSE.modules)), 27)

    def test_new_attempts_consume_evidence_once(self):
        module = COURSE.modules[0]
        task = COURSE.exercise(next(item for item in module["exercises"] if item["role"] == "placement"))
        first = self.progress.begin_attempt(COURSE, module["id"], task, module["placement_question"])
        second = self.progress.begin_attempt(COURSE, module["id"], task, module["placement_question"])
        fresh = self.progress.db.execute("SELECT fresh FROM learning_attempt ORDER BY rowid").fetchall()
        self.assertEqual(fresh, [(1,), (0,)])
        self.progress.finish_attempt(first, "PASS", True)
        self.progress.finish_attempt(first, "FAIL", False)
        self.assertEqual(self.progress.state(COURSE, module["id"]), "PLACED")
        self.progress.finish_attempt(second, "PASS", True)
        self.assertEqual(self.progress.state(COURSE, module["id"]), "REVIEW")

    def test_previous_course_attempts_migrate_to_versioned_completion(self):
        module = COURSE.modules[0]
        task = COURSE.exercise(module["exercises"][0])
        attempt = self.progress.begin_attempt(COURSE, module["id"], task)
        self.progress.finish_attempt(attempt, "PASS")
        self.progress.complete(task.id)
        self.progress.save("# älterer Kursentwurf", task.id)
        with self.progress.db:
            self.progress.db.execute("DELETE FROM settings WHERE key='versioned-completion'")
        reopened = Progress(Path(self.temp.name) / "progress.sqlite")
        self.assertTrue(reopened.passed(task.id, COURSE.version))
        self.assertEqual(reopened.draft(task.id), "# älterer Kursentwurf")
        reopened.db.close()

    def test_completion_is_versioned_while_drafts_are_retained(self):
        item = COURSE.modules[0]["exercises"][0]["id"]
        self.progress.save("# Entwurf", item)
        self.progress.complete(item, COURSE.version)
        self.assertTrue(self.progress.passed(item, COURSE.version))
        self.assertFalse(self.progress.passed(item, "new-version"))
        self.assertFalse(self.progress.passed(item))
        self.assertEqual(self.progress.draft(item), "# Entwurf")

    def test_bad_course_rejected_before_use(self):
        path = Path(self.temp.name) / "bad.json"
        source = Path(__file__).parent / "courses/python/de/beginner/course.json"
        data = json.loads(source.read_text(encoding="utf-8"))
        data["modules"][1]["prerequisites"] = [data["modules"][2]["id"]]
        path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(ValueError):
            load_curriculum(path)
        data["schema_version"] = "unbekannt"
        path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(ValueError):
            load_curriculum(path)


if __name__ == "__main__":
    unittest.main()
