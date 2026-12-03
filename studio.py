"""Qt-Desktop-Runner für eigenen, vertrauenswürdigen Übungscode."""
import os
import sys
import tempfile
from pathlib import Path
from PySide6.QtCore import QProcess, QProcessEnvironment, QTimer, Qt, Signal
from PySide6.QtWidgets import QApplication, QLabel, QPlainTextEdit, QScrollArea, QVBoxLayout, QWidget
from learning_studio.storage import Progress
from learning_studio.desktop_widgets import CodeEditor, TextButton as QPushButton
from learning_studio.languages import LANGUAGES, Command, ExecutionPlan, ServiceRequest, current_platform


class Studio(QWidget):
    graded = Signal(str)

    def __init__(self, progress, exercise=None, registry=LANGUAGES):
        if exercise is None:
            from course import EXERCISE
            exercise = EXERCISE
        super().__init__()
        self.progress = progress
        self.registry = registry
        self.exercise = exercise
        self.before_start = lambda: True
        self.running = False
        self.hide_details = False
        self.temp = None
        self.service = None
        self.setWindowTitle("GitDone · Learning Studio")
        layout = QVBoxLayout(self)
        self.description = QLabel()
        self.description.setWordWrap(True)
        self.description_scroll = QScrollArea()
        self.description_scroll.setWidgetResizable(True)
        self.description_scroll.setMinimumHeight(64)
        self.description_scroll.setMaximumHeight(112)
        self.description_scroll.setWidget(self.description)
        layout.addWidget(self.description_scroll)
        self.editor = CodeEditor()
        self.editor.textChanged.connect(self.save_draft)
        layout.addWidget(self.editor)
        self.run_button = QPushButton("Code prüfen")
        self.run_button.setObjectName("primaryAction")
        self.stop_button = QPushButton("Stoppen")
        self.stop_button.setEnabled(False)
        layout.addWidget(self.run_button)
        layout.addWidget(self.stop_button)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMinimumSize(0, 0)
        layout.addWidget(self.log)
        self.run_button.clicked.connect(self.start)
        self.stop_button.clicked.connect(lambda: self.abort("CANCELLED", "Abgebrochen"))
        self.proc = QProcess(self)
        self.proc.readyReadStandardOutput.connect(self.read)
        self.proc.readyReadStandardError.connect(self.read)
        self.proc.finished.connect(self.finished)
        self.proc.errorOccurred.connect(self.error)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(lambda: self.abort("FAIL", "Zeitlimit erreicht"))
        self.set_exercise(exercise)

    def save_draft(self):
        self.progress.save(self.editor.toPlainText(), self.exercise.id)

    def set_exercise(self, exercise):
        if self.running:
            raise RuntimeError("Die laufende Prüfung muss zuerst beendet werden")
        previously_blocked = self.editor.blockSignals(True)
        self.exercise = exercise
        self.module = self.registry.get(exercise.language)
        self.editor.set_module(self.module)
        capability = self.module.capability(current_platform())
        self.run_button.setEnabled(capability.available)
        scope = ("Der Worker besitzt die App-Berechtigungen und kann auf App-Dateien zugreifen."
                 if current_platform() == "android" else "Der Worker hat Zugriff auf Dateien und Netzwerk deines Benutzerkontos.")
        self.description.setText(exercise.title + "\n" + exercise.description +
                                 "\nFühre nur eigenen Code aus. " + scope)
        self.editor.setPlainText(self.progress.draft(exercise.id, exercise.starter))
        self.editor.blockSignals(previously_blocked)
        self.log.clear()
        self.run_button.setToolTip(capability.reason)
        if not capability.available:
            self.description.setText(self.description.text() + "\n" + capability.reason)
            self.log.setPlainText(capability.reason)
        elif self.progress.passed(exercise.id, exercise.course_version):
            self.log.setPlainText("Diese Aufgabe hast du bereits gelöst.")

    def start(self):
        if self.running or not self.before_start():
            return
        self.source = self.editor.toPlainText()
        self.index = 0
        self.correct = True
        self.reason = ""
        self.forced_outcome = None
        self.running = True
        self.run_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.log.clear()
        capability = self.module.capability(current_platform())
        if not capability.available:
            self.log.setPlainText(capability.reason)
            self.finish_run("UNAVAILABLE")
            return
        preflight = self.module.grader.preflight(self.source, self.exercise.structural_requirements)
        if preflight.outcome != "READY":
            self.log.setPlainText(preflight.message)
            self.finish_run(preflight.outcome)
            return
        self.next_case()

    def next_case(self):
        self.output = bytearray()
        self.stderr = bytearray()
        self.output_used = 0
        try:
            self.temp = tempfile.TemporaryDirectory()
            plan = self.module.prepare(self.source, Path(self.temp.name))
            if isinstance(plan, Command):
                self.commands = [plan]
            elif isinstance(plan, ExecutionPlan):
                self.commands = list(plan.setup) + [plan.run]
            elif isinstance(plan, ServiceRequest):
                self.start_service(plan)
                return
            else:
                raise ValueError("Die Sprachlaufzeit liefert keinen gültigen Ausführungsplan.")
        except (OSError, ValueError, RuntimeError) as error:
            self.log.appendPlainText(f"Ausführung nicht verfügbar: {error}")
            self.finish_run("UNAVAILABLE")
            return
        env = QProcessEnvironment()
        for key in ("SystemRoot", "WINDIR"):
            if key in os.environ:
                env.insert(key, os.environ[key])
        self.proc.setProcessEnvironment(env)
        self.proc.setWorkingDirectory(self.temp.name)
        self.timer.start(self.exercise.timeout_ms)
        self.start_command()

    def start_service(self, plan):
        if plan.runtime_id != "python.p4a.service.v1" or current_platform() != "android":
            raise ValueError("Für diese Plattform ist kein gebündelter Service-Adapter verfügbar.")
        if self.service is None:
            from learning_studio.android_controller import AndroidWorker
            self.service = AndroidWorker(self)
            self.service.stdout.connect(lambda data: self.output.extend(data))
            self.service.stderr.connect(lambda data: self.stderr.extend(data))
            self.service.finished.connect(self.service_finished)
            QApplication.instance().applicationStateChanged.connect(self.application_state)
        value = self.exercise.cases[self.index][0]
        if self.exercise.comparison == "legacy":
            value += "\n"
        self.current_is_run = True
        self.service.start(plan.source, value, self.exercise.timeout_ms, self.exercise.max_output_bytes)

    def application_state(self, state):
        if state != Qt.ApplicationState.ApplicationActive and self.service and self.running:
            self.abort("CANCELLED", "App pausiert")

    def service_finished(self, code, reason):
        if reason == "unavailable":
            self.forced_outcome = "UNAVAILABLE"
            self.reason = "Das Prozessende konnte nicht bestätigt werden. Bitte die App neu starten."
        elif reason != "ok":
            self.reason = self.reason or {"timeout": "Zeitlimit erreicht", "output_limit": "Ausgabelimit erreicht",
                                         "stopped": "Abgebrochen", "start_failed": "Worker konnte nicht starten",
                                         "error": "Fehler im Worker"}.get(reason, "Worker-Fehler")
        self.finished(code)

    def start_command(self):
        command = self.commands.pop(0)
        self.current_is_run = not self.commands
        self.proc.start(command.executable, list(command.arguments))
        value = self.exercise.cases[self.index][0] if self.current_is_run else ""
        if self.current_is_run and self.exercise.comparison == "legacy":
            value += "\n"
        self.proc.write(value.encode("utf-8"))
        self.proc.closeWriteChannel()

    def read(self):
        if self.service is not None and current_platform() == "android":
            return
        for chunk, destination in ((bytes(self.proc.readAllStandardOutput()), self.output),
                                   (bytes(self.proc.readAllStandardError()), self.stderr)):
            room = max(0, self.exercise.max_output_bytes - self.output_used)
            destination.extend(chunk[:room])
            self.output_used += min(len(chunk), room)
            if len(chunk) > room:
                self.abort("FAIL", "Ausgabelimit erreicht")

    def abort(self, outcome, message):
        if self.running:
            self.forced_outcome = outcome
            self.reason = message
            if self.service is not None and current_platform() == "android":
                self.service.stop("stopped" if outcome == "CANCELLED" else "error")
            else:
                self.proc.kill()

    def error(self, error):
        if error == QProcess.ProcessError.FailedToStart and self.running:
            self.log.appendPlainText("Die Sprachlaufzeit konnte nicht starten.")
            self.finish_run("UNAVAILABLE")

    def finished(self, code, *args):
        if not self.running:
            return
        self.read()
        if not self.current_is_run and not self.reason and code == 0:
            self.output.clear()
            self.stderr.clear()
            self.start_command()
            return
        self.timer.stop()
        if self.temp is not None:
            self.temp.cleanup()
            self.temp = None
        value, expected = self.exercise.cases[self.index]
        actual = self.output.decode("utf-8", errors="replace")
        errors = self.stderr.decode("utf-8", errors="replace")
        ok = self.current_is_run and not self.reason and code == 0 and self.module.grader.compare(actual, expected, self.exercise.comparison)
        self.correct &= ok
        status = "richtig" if ok else "erneut versuchen"
        if not self.hide_details:
            self.log.appendPlainText(f"Eingabe {value!r} · {status}\nErwartet: {expected!r}\nErhalten: {actual!r}")
        if errors and not self.hide_details:
            self.log.appendPlainText(errors)
        if self.reason:
            self.log.appendPlainText(self.reason)
        self.index += 1
        if not self.reason and code == 0 and self.index < len(self.exercise.cases):
            self.next_case()
            return
        self.finish_run(self.forced_outcome or ("PASS" if self.correct else "FAIL"))

    def finish_run(self, outcome):
        self.timer.stop()
        if self.temp is not None:
            self.temp.cleanup()
            self.temp = None
        if outcome == "PASS":
            self.progress.complete(self.exercise.id, self.exercise.course_version)
            self.log.appendPlainText("Aufgabe abgeschlossen.")
        self.running = False
        self.run_button.setEnabled(self.module.capability(current_platform()).available)
        self.stop_button.setEnabled(False)
        self.graded.emit(outcome)
        if getattr(self, "_close_requested", False):
            QTimer.singleShot(0, self.close)

    def closeEvent(self, event):
        if self.running:
            self.abort("CANCELLED", "Fenster geschlossen")
            if self.service is not None and current_platform() == "android":
                self._close_requested = True
                event.ignore()
                return
            self.proc.waitForFinished(3000)
        super().closeEvent(event)


if __name__ == "__main__":
    from learning_studio.app import main
    sys.exit(main())
