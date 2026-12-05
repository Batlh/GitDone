"""Zweites Testmodul prüft Sprachneutralität, ohne eine produktive Sprache hinzuzufügen."""
import json
from dataclasses import replace
import os
from pathlib import Path
import sys
import tempfile
from time import monotonic
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from learning_studio.curriculum import load_curriculum
from learning_studio.grading import compare_output
from learning_studio.languages import (Capability, Command, CourseManifest, EditorSpec,
                                      ExecutionPlan, Languages, Preflight, PythonLanguage)
from learning_studio.storage import Progress
from learning_studio.desktop import LearningWindow
from studio import Studio

APP = QApplication.instance() or QApplication([])


class FixtureSyntax:
    def spans(self, text, previous_state):
        return ([(0, 3, "keyword")] if text.startswith("SAY") else []), 0


class FixtureGrader:
    def preflight(self, source, requirements):
        if not source.startswith("SAY "):
            return Preflight("FAIL", "Die Testanweisung beginnt mit SAY.")
        return Preflight()

    def compare(self, actual, expected, comparison):
        return compare_output(actual, expected, comparison)


class FixtureModule:
    api_version = 1
    module_version = "1.0.0-test"
    runtime_id = "fixture.test-only.v1"
    id = "fixture"
    name = "Testmodul"
    editor = EditorSpec(".fixture", 2, FixtureSyntax())
    grader = FixtureGrader()

    def __init__(self, path, available=True):
        self.available = available
        self.courses = (CourseManifest("fixture.de.intro", "fixture", "1.0.0-test",
                                      "Testkurs", "de-DE", path, "2.0.0-candidate"),)

    def capability(self, platform):
        return Capability(self.available, "" if self.available else "Auf dieser Plattform fehlt der Test-Runner.")

    def prepare(self, source, workspace):
        setup = Command(sys.executable, ("-I", "-X", "utf8", "-c", "pass"))
        run = Command(sys.executable, ("-I", "-X", "utf8", "-c",
                                      "import sys; print(sys.argv[1])", source[4:]))
        return ExecutionPlan(run, (setup,))


def fixture_course(path):
    source = Path(__file__).parent / "courses/python/de/beginner/course.json"
    data = json.loads(source.read_text(encoding="utf-8").replace("py.de.beginner", "fixture.de.intro").replace("python.", "fixture."))
    data["language"] = "fixture"
    data["title"] = "Testkurs"
    data["modules"] = data["modules"][:1]
    module = data["modules"][0]
    known = set(module["competency_ids"])
    data["competencies"] = [item for item in data["competencies"] if item["id"] in known]
    for lesson in module["lessons"]:
        lesson["example"] = {"source": "SAY Hallo", "stdin": "", "stdout": "Hallo\n"}
    for task in module["exercises"]:
        task["starter"] = ""
        task["reference_solution"] = "SAY Hallo"
        task["tests"] = [{"stdin": "", "stdout": "Hallo\n"}]
        task["structural_requirements"] = [{"kind": "fixture.say", "parameter": "module-owned"}]
    path.write_text(json.dumps(data), encoding="utf-8")


class ModuleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name)
        fixture_course(self.path / "course.json")
        self.module = FixtureModule(self.path / "course.json")
        self.registry = Languages()
        self.registry.register(PythonLanguage())
        self.registry.register(self.module)
        self.course = load_curriculum(self.path / "course.json", self.module.courses[0])
        self.progress = Progress(self.path / "progress.sqlite")
        self.windows = []

    def tearDown(self):
        for window in self.windows:
            window.close()
        self.progress.db.close()
        self.temp.cleanup()

    def test_second_module_grader_editor_and_async_setup_plan(self):
        task = self.course.exercise(self.course.modules[0]["exercises"][0])
        window = Studio(self.progress, task, self.registry)
        self.windows.append(window)
        with patch("learning_studio.adapters.python.PythonGrader.preflight", side_effect=AssertionError("Python grader used for fixture")):
            window.editor.setPlainText("SAY Hallo")
            window.run_button.click()
            deadline = monotonic() + 10
            while window.running:
                APP.processEvents()
                self.assertLess(monotonic(), deadline)
        self.assertIn("Aufgabe abgeschlossen", window.log.toPlainText())
        window.editor.clear()
        QTest.keyClick(window.editor, Qt.Key.Key_Tab)
        self.assertEqual(window.editor.toPlainText(), "  ")

    def test_missing_platform_runner_keeps_content_and_draft(self):
        self.module.available = False
        window = LearningWindow(self.progress, self.course, self.registry)
        self.windows.append(window)
        window.begin_button.click()
        self.assertFalse(window.studio.run_button.isEnabled())
        self.assertIn("fehlt", window.studio.log.toPlainText())
        window.studio.editor.setPlainText("SAY Entwurf")
        self.assertEqual(self.progress.draft(window.studio.exercise.id), "SAY Entwurf")
        self.assertNotEqual(self.progress.state(self.course, self.course.modules[0]["id"]), "MASTERED")

    def test_progress_and_evidence_are_separate_per_module(self):
        module = self.course.modules[0]
        task = self.course.exercise(next(item for item in module["exercises"] if item["role"] == "placement"))
        attempt = self.progress.begin_attempt(self.course, module["id"], task, module["placement_question"])
        self.progress.finish_attempt(attempt, "PASS", True)
        python_course = load_curriculum()
        self.assertEqual(self.progress.state(self.course, module["id"]), "PLACED")
        self.assertEqual(self.progress.states(python_course), {})

    def test_unknown_module_api_and_duplicate_course_ids_are_rejected(self):
        invalid = FixtureModule(self.path / "course.json")
        invalid.api_version = 99
        with self.assertRaises(ValueError):
            Languages().register(invalid)
        invalid.api_version = 1
        invalid.courses = (CourseManifest("py.de.beginner", "fixture", "1", "Test", "de-DE",
                                          self.path / "course.json", "2.0.0-candidate"),)
        modules = Languages()
        modules.register(PythonLanguage())
        with self.assertRaises(ValueError):
            modules.register(invalid)

    def test_course_cannot_select_an_executable_plugin(self):
        data = json.loads((self.path / "course.json").read_text())
        data["executable_plugin"] = "unreviewed.module:run"
        (self.path / "course.json").write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(ValueError):
            load_curriculum(self.path / "course.json", self.module.courses[0])

    def test_persisted_course_owner_prevents_reassignment(self):
        module = self.course.modules[0]
        self.progress.start_learning(self.course, module["id"])
        impostor = replace(self.course, language="different")
        with self.assertRaises(ValueError):
            self.progress.states(impostor)
        reopened = Progress(self.path / "progress.sqlite")
        with self.assertRaises(ValueError):
            reopened.start_learning(impostor, module["id"])
        self.assertEqual(reopened.state(self.course, module["id"]), "LEARNING")
        reopened.db.close()

    def test_legacy_registration_cannot_expose_versionless_courses(self):
        class Legacy:
            id = "legacy"
            name = "Legacy"
            courses = (CourseManifest("legacy.course", "legacy", "1", "Test", "de-DE",
                                      self.path / "course.json", "2.0.0-candidate"),)
            def prepare(self, source, workspace):
                return Command(sys.executable, ())
        with self.assertRaises(ValueError):
            Languages().register(Legacy())

    def test_responsive_navigation_and_stop(self):
        window = LearningWindow(self.progress)
        self.windows.append(window)
        window.resize(1440, 900)
        window.show()
        window.begin_button.click()
        APP.processEvents()
        self.assertTrue(window.editor_panel.isVisible())
        self.assertTrue(window.studio.editor.isVisible())
        self.assertTrue(window.studio.log.isVisible())
        window.resize(320, 640)
        APP.processEvents()
        self.assertEqual(window.width(), 320)
        self.assertLessEqual(window.study.width(), window.study_scroll.viewport().width())
        window.studio.editor.setPlainText("print('bereit')\nwhile True: pass")
        window.studio.run_button.click()
        APP.processEvents()
        self.assertTrue(window.global_stop.isEnabled())
        self.assertTrue(window.global_stop.isVisible())
        window.global_stop.click()
        deadline = monotonic() + 10
        while window.studio.running:
            APP.processEvents()
            self.assertLess(monotonic(), deadline)
        self.assertFalse(window.global_stop.isVisible())
        self.assertIn("Abgebrochen", window.studio.log.toPlainText())
        window.font_size.setValue(30)
        window.open_page("settings")
        APP.processEvents()
        self.assertEqual(window.width(), 320)
        self.assertLessEqual(window.settings_page.width(), window.settings_scroll.viewport().width())
        self.assertFalse(window.windowIcon().isNull())

    def test_qa_desktop_actions_and_large_mobile_course_title(self):
        window = LearningWindow(self.progress)
        self.windows.append(window)
        window.resize(1280, 800)
        window.show()
        window.begin_button.click()
        for _ in range(10): APP.processEvents()
        viewport = window.study_scroll.viewport()
        self.assertEqual(window.study_scroll.verticalScrollBar().maximum(), 0)
        for button in (window.hint_button, window.solution_button, window.example_button):
            self.assertLess(button.mapTo(viewport, button.rect().bottomLeft()).y(), viewport.height())
        window.resize(390, 780)
        window.font_size.setValue(30)
        for _ in range(10): APP.processEvents()
        self.assertEqual(window.width(), 390)
        self.assertTrue(window.course_title.isVisible())
        self.assertEqual(window.course_title.text(), window.course_selector.currentText())
        self.assertGreaterEqual(window.course_title.height(), window.course_title.heightForWidth(window.course_title.width()))

    def test_dashboard_and_large_font_navigation_fit_viewport(self):
        window = LearningWindow(self.progress)
        self.windows.append(window)
        window.resize(1100, 800)
        window.show()
        for _ in range(15): APP.processEvents()
        viewport = window.dashboard_scroll.viewport()
        self.assertLessEqual(window.welcome.width(), viewport.width())
        for card in window._cards:
            self.assertLessEqual(card.mapTo(viewport, card.rect().topRight()).x(), viewport.width())
        window.font_size.setValue(30)
        for _ in range(15): APP.processEvents()
        for button in window.nav_buttons.values():
            self.assertGreaterEqual(button.label.width(), button.label.fontMetrics().horizontalAdvance(button.text()))
        window.resize(390, 780)
        for _ in range(15): APP.processEvents()
        self.assertEqual(window.width(), 390)
        self.assertEqual(window.nav_buttons["settings"].text(), "Mehr")

    def test_frozen_runtime_is_explicitly_bundled(self):
        module = PythonLanguage()
        with patch.object(sys, "frozen", True, create=True), patch.object(sys, "_MEIPASS", str(self.path), create=True):
            self.assertFalse(module.capability("windows").available)
            runtime = self.path / "runtime/python.exe"
            runtime.parent.mkdir()
            runtime.touch()
            self.assertTrue(module.capability("windows").available)
            self.assertEqual(module.runtime_executable("windows"), runtime)
            self.assertFalse(module.capability("android").available)

    def test_frozen_linux_runtime_requires_bundled_executable(self):
        module = PythonLanguage()
        with patch.object(sys, "frozen", True, create=True), patch.object(sys, "_MEIPASS", str(self.path), create=True), patch('learning_studio.adapters.python.current_platform',return_value='linux'):
            self.assertFalse(module.capability("linux").available)
            runtime=self.path/'runtime/bin/python3.14';runtime.parent.mkdir(parents=True);runtime.touch();runtime.chmod(0o755)
            self.assertTrue(module.capability("linux").available)
            self.assertEqual(module.runtime_executable(),runtime)
            self.assertFalse(module.capability("macos").available)
            if os.name != 'nt':
                runtime.chmod(0o644)
                self.assertFalse(module.capability("linux").available)
    @unittest.skipIf(os.name == 'nt', 'Native Linux symlink boundary check')
    def test_frozen_linux_runtime_cannot_escape_bundle(self):
        module=PythonLanguage();runtime=self.path/'runtime/bin/python3.14';runtime.parent.mkdir(parents=True)
        runtime.symlink_to(sys.executable)
        with patch.object(sys,"frozen",True,create=True),patch.object(sys,"_MEIPASS",str(self.path),create=True):
            self.assertFalse(module.capability("linux").available)
    def test_manifest_owner_must_match_language(self):
        data = json.loads((self.path / "course.json").read_text())
        data["language"] = "python"
        (self.path / "course.json").write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(ValueError):
            load_curriculum(self.path / "course.json", self.module.courses[0])


if __name__ == "__main__":
    unittest.main()
