"""Qt-Desktop-Runner für eigenen, vertrauenswürdigen Übungscode."""
import os
import sys
import tempfile
from pathlib import Path
from PySide6.QtCore import QProcess, QProcessEnvironment, QTimer, Signal
from PySide6.QtWidgets import QApplication, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget
from course import EXERCISE, Progress
from learning_studio.languages import LANGUAGES
from learning_studio.grading import ast_check, compare_output


class Studio(QWidget):
    graded = Signal(str)

    def __init__(self, progress, exercise=EXERCISE):
        super().__init__()
        self.progress = progress
        self.exercise = exercise
        self.before_start = lambda: True
        self.running = False
        self.hide_details = False
        self.temp = None
        self.setWindowTitle("GitDone · Learning Studio")
        layout = QVBoxLayout(self)
        self.description = QLabel()
        self.description.setWordWrap(True)
        layout.addWidget(self.description)
        self.editor = QPlainTextEdit()
        self.editor.textChanged.connect(self.save_draft)
        layout.addWidget(self.editor)
        self.run_button = QPushButton("Code prüfen")
        self.stop_button = QPushButton("Stoppen")
        self.stop_button.setEnabled(False)
        layout.addWidget(self.run_button)
        layout.addWidget(self.stop_button)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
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
        self.exercise = exercise
        self.description.setText(exercise.title + "\n" + exercise.description +
                                 "\nFühre nur eigenen Code aus. Der Worker hat Zugriff auf Dateien "
                                 "und Netzwerk deines Windows-Kontos.")
        self.editor.blockSignals(True)
        self.editor.setPlainText(self.progress.draft(exercise.id, exercise.starter))
        self.editor.blockSignals(False)
        self.log.clear()
        if self.progress.passed(exercise.id, exercise.course_version):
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
        try:
            if not ast_check(self.source, self.exercise.structural_requirements):
                self.log.setPlainText("Prüfe die in der Aufgabe verlangten Sprachkonstrukte.")
                self.finish_run("FAIL")
                return
        except SyntaxError as error:
            self.log.setPlainText(f"SyntaxError in Zeile {error.lineno}: {error.msg}")
            self.finish_run("FAIL")
            return
        except ValueError as error:
            self.log.setPlainText(str(error))
            self.finish_run("UNAVAILABLE")
            return
        self.next_case()

    def next_case(self):
        self.output = bytearray()
        self.stderr = bytearray()
        try:
            self.temp = tempfile.TemporaryDirectory()
            command = LANGUAGES.get(self.exercise.language).prepare(self.source, Path(self.temp.name))
        except (OSError, ValueError) as error:
            self.log.appendPlainText(f"Ausführung nicht verfügbar: {error}")
            self.finish_run("UNAVAILABLE")
            return
        env = QProcessEnvironment()
        for key in ("SystemRoot", "WINDIR"):
            if key in os.environ:
                env.insert(key, os.environ[key])
        self.proc.setProcessEnvironment(env)
        self.proc.setWorkingDirectory(self.temp.name)
        self.proc.start(command.executable, list(command.arguments))
        value = self.exercise.cases[self.index][0]
        if self.exercise.comparison == "legacy":
            value += "\n"
        self.proc.write(value.encode("utf-8"))
        self.proc.closeWriteChannel()
        self.timer.start(self.exercise.timeout_ms)

    def read(self):
        for chunk, destination in ((bytes(self.proc.readAllStandardOutput()), self.output),
                                   (bytes(self.proc.readAllStandardError()), self.stderr)):
            room = max(0, self.exercise.max_output_bytes - len(self.output) - len(self.stderr))
            destination.extend(chunk[:room])
            if len(chunk) > room:
                self.abort("FAIL", "Ausgabelimit erreicht")

    def abort(self, outcome, message):
        if self.running:
            self.forced_outcome = outcome
            self.reason = message
            self.proc.kill()

    def error(self, error):
        if error == QProcess.ProcessError.FailedToStart and self.running:
            self.log.appendPlainText("Die Sprachlaufzeit konnte nicht starten.")
            self.finish_run("UNAVAILABLE")

    def finished(self, code, *args):
        if not self.running:
            return
        self.timer.stop()
        self.read()
        if self.temp is not None:
            self.temp.cleanup()
            self.temp = None
        value, expected = self.exercise.cases[self.index]
        actual = self.output.decode("utf-8", errors="replace")
        errors = self.stderr.decode("utf-8", errors="replace")
        ok = not self.reason and code == 0 and compare_output(actual, expected, self.exercise.comparison)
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
        self.run_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.graded.emit(outcome)

    def closeEvent(self, event):
        if self.running:
            self.abort("CANCELLED", "Fenster geschlossen")
            self.proc.waitForFinished(3000)
        super().closeEvent(event)


if __name__ == "__main__":
    from learning_studio.desktop import LearningWindow
    app = QApplication(sys.argv)
    folder = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "GitDone"
    folder.mkdir(exist_ok=True)
    window = LearningWindow(Progress(folder / "fortschritt.sqlite"))
    window.resize(1100, 800)
    window.show()
    sys.exit(app.exec())
