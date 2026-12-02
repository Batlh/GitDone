"""Funktionstest der Desktop-Oberfläche mit echten Python-Prozessen."""
import os
import tempfile
from pathlib import Path
from time import monotonic
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from studio import Progress, Studio

app = QApplication([])
def run(source, stop=False):
    window.editor.setPlainText(source)
    window.run_button.click()
    if stop:
        window.stop_button.click()
    deadline = monotonic() + 15
    while not window.run_button.isEnabled():
        app.processEvents()
        assert monotonic() < deadline, "Prüfung hängt"
    return window.log.toPlainText()

with tempfile.TemporaryDirectory() as folder:
    db = Path(folder) / "test.sqlite"
    progress = Progress(db)
    window = Studio(progress)
    assert "erneut versuchen" in run("print('Normalbetrieb')")
    assert not progress.passed()
    assert "SyntaxError" in run("if :")
    assert "Zeitlimit" in run("while True: pass")
    assert "Abgebrochen" in run("while True: pass", stop=True)
    assert "Ausgabelimit" in run("print('A' * 20000)")
    source = "x=float(input())\nprint('Normalbetrieb' if x <= 16 else 'Überlast' if x <= 20 else 'Abschaltung')"
    assert run(source).count("· richtig") == 7
    progress.db.close()
    reopened = Progress(db)
    assert reopened.draft() == source and reopened.passed()
    reopened.db.close()
    window.close()
print("Desktop-Prüfung bestanden")
