"""Shared offline application entry for desktop and Android."""
import os
from pathlib import Path
import sys
import tempfile
from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import QApplication
from .storage import Progress
from .languages import current_platform


def main():
    from .desktop import LearningWindow
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("GitDone")
    app.setOrganizationName("Batlh")
    if current_platform() == "android":
        cache = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation))
        cache.mkdir(parents=True, exist_ok=True)
        tempfile.tempdir = str(cache)
    testing = "--self-test" in sys.argv
    workspace = tempfile.TemporaryDirectory(prefix="gitdone-selftest-") if testing else None
    if workspace:
        folder = Path(workspace.name)
    elif current_platform() == "android":
        folder = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)) / "GitDone"
    else:
        folder = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "GitDone"
    folder.mkdir(parents=True, exist_ok=True)
    progress = Progress(folder / "fortschritt.sqlite")
    window = LearningWindow(progress)
    if current_platform() != "android":
        window.resize(1100, 800)
    window.show()
    if testing:
        from .selftest import configure
        configure(window, app)
    try:
        return app.exec()
    finally:
        window.close()
        progress.db.close()
        if workspace:
            workspace.cleanup()
