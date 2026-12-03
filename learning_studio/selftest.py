"""Prüft die gebaute Anwendung über denselben Qt- und Worker-Einstieg."""
from PySide6.QtCore import QTimer

def configure(window, app):
    deadline = QTimer(window)
    deadline.setSingleShot(True)
    deadline.timeout.connect(lambda: app.exit(2))
    deadline.start(20000)
    window._selftest_deadline = deadline

    def completed(outcome):
        deadline.stop()
        app.exit(0 if outcome == "PASS" else 1)

    def start():
        window.begin_button.click()
        window.studio.graded.connect(completed)
        window.studio.editor.setPlainText(window.tasks.currentData()["reference_solution"])
        window.studio.run_button.click()

    QTimer.singleShot(0, start)
