"""Windows-Desktop-Spike für vertrauenswürdigen eigenen Übungscode."""
import os
import sys
import tempfile
from pathlib import Path
from PySide6.QtCore import QProcess, QProcessEnvironment, QTimer
from PySide6.QtWidgets import (QApplication, QLabel, QPlainTextEdit, QPushButton,
                               QVBoxLayout, QWidget)
from course import CASES, Progress, evaluate


class Studio(QWidget):
    def __init__(self, progress):
        super().__init__()
        self.progress = progress
        self.setWindowTitle("GitDone · Python Learning Studio")
        layout = QVBoxLayout(self)
        label = QLabel("Bedingungen · Strommesswert\nLies mit input() einen Wert in Ampere ein. "
                       "Gib bis einschließlich 16 A Normalbetrieb aus, bis einschließlich 20 A "
                       "Überlast, darüber Abschaltung. Verwende für die Prüfung eine reine Ergebniszeile.\n"
                       "Didaktisches Beispiel. Führe hier nur eigenen Code aus. Der Worker hat Zugriff "
                       "auf Dateien und Netzwerk deines Windows-Kontos.")
        label.setWordWrap(True)
        layout.addWidget(label)
        self.editor = QPlainTextEdit()
        self.editor.setPlainText(progress.draft())
        self.editor.textChanged.connect(lambda: progress.save(self.editor.toPlainText()))
        layout.addWidget(self.editor)
        self.run_button = QPushButton("Sieben Eingaben prüfen")
        self.stop_button = QPushButton("Stoppen")
        self.stop_button.setEnabled(False)
        layout.addWidget(self.run_button)
        layout.addWidget(self.stop_button)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        if progress.passed():
            self.log.setPlainText("Diese Aufgabe hast du bereits gelöst.")
        layout.addWidget(self.log)
        self.run_button.clicked.connect(self.start)
        self.stop_button.clicked.connect(lambda: self.abort("Abgebrochen"))
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self.read)
        self.proc.finished.connect(self.finished)
        self.proc.errorOccurred.connect(self.error)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(lambda: self.abort("Zeitlimit erreicht"))
        self.temp = None

    def start(self):
        self.source = self.editor.toPlainText()
        self.index = 0
        self.correct = True
        self.log.clear()
        self.run_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.next_case()

    def next_case(self):
        self.reason = ""
        self.output = bytearray()
        self.temp = tempfile.TemporaryDirectory()
        script = Path(self.temp.name) / "uebung.py"
        script.write_text(self.source, encoding="utf-8")
        env = QProcessEnvironment()
        for key in ("SystemRoot", "WINDIR"):
            if key in os.environ:
                env.insert(key, os.environ[key])
        self.proc.setProcessEnvironment(env)
        self.proc.setWorkingDirectory(self.temp.name)
        self.proc.start(sys.executable, ["-I", "-X", "utf8", "-u", str(script)])
        self.proc.write((CASES[self.index][0] + "\n").encode())
        self.proc.closeWriteChannel()
        self.timer.start(3000)

    def read(self):
        chunk = bytes(self.proc.readAllStandardOutput())
        room = 16384 - len(self.output)
        self.output.extend(chunk[:room])
        if len(chunk) > room:
            self.abort("Ausgabelimit erreicht")

    def abort(self, message):
        self.reason = message
        self.proc.kill()

    def error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.reason = "Python konnte nicht starten."
            self.finished(1)

    def finished(self, code, *args):
        self.timer.stop()
        self.read()
        self.temp.cleanup()
        self.temp = None
        value, expected = CASES[self.index]
        actual = self.output.decode("utf-8", errors="replace")
        ok = not self.reason and code == 0 and evaluate(actual, expected)
        self.correct &= ok
        status = "richtig" if ok else "erneut versuchen"
        self.log.appendPlainText(f"{value} A · {status}\nErwartet: {expected}\nErhalten: {self.reason or actual.rstrip() or '(leer)'}")
        self.index += 1
        if not self.reason and code == 0 and self.index < len(CASES):
            self.next_case()
            return
        if self.correct:
            self.progress.complete()
            self.log.appendPlainText("Aufgabe abgeschlossen.")
        self.run_button.setEnabled(True)
        self.stop_button.setEnabled(False)

    def closeEvent(self, event):
        if self.temp is not None:
            self.abort("Fenster geschlossen")
            self.proc.waitForFinished(3000)
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    folder = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "GitDone"
    folder.mkdir(exist_ok=True)
    window = Studio(Progress(folder / "fortschritt.sqlite"))
    window.resize(720, 640)
    window.show()
    sys.exit(app.exec())
