"""Exercise the actual app entry, live worker cancellation and next task."""
import json
from pathlib import Path
import sys
from PySide6.QtCore import QElapsedTimer, QProcess, QTimer
from .languages import current_platform


def configure(window, app):
    report_path = None
    if "--self-test-report" in sys.argv:
        index = sys.argv.index("--self-test-report")
        if index + 1 >= len(sys.argv) or not Path(sys.argv[index + 1]).is_absolute():
            raise ValueError("Self-test report requires an absolute output path")
        report_path = Path(sys.argv[index + 1])
    details = {"platform": current_platform(), "stop_before_timeout": "PENDING",
               "next_task_grading": "PENDING", "status": "RUNNING"}
    context = {"phase": "starting"}
    elapsed = QElapsedTimer()
    poll = QTimer(window)
    poll.setInterval(10)
    deadline = QTimer(window)
    deadline.setSingleShot(True)
    window._selftest_timers = (poll, deadline)

    def finish(code, reason):
        if context["phase"] == "done":
            return
        context["phase"] = "done"
        poll.stop()
        deadline.stop()
        details.update(status="PASS" if code == 0 else "FAIL", reason=reason)
        if report_path is not None:
            try:
                report_path.write_text(json.dumps(details, indent=2) + "\n", encoding="utf-8")
            except OSError:
                code = 3
        app.exit(code)

    deadline.timeout.connect(lambda: finish(2, "Self-test deadline reached"))
    deadline.start(20000)

    def next_task():
        if window.tasks.count() < 2:
            finish(1, "A distinct normal follow-up task is required")
            return
        window.tasks.setCurrentIndex(1)
        if window.studio.exercise.id == details["cancelled_task"]:
            finish(1, "Follow-up task must differ from cancelled task")
            return
        details["next_task"] = window.studio.exercise.id
        context["phase"] = "followup"
        window.studio.editor.setPlainText(window.tasks.currentData()["reference_solution"])
        window.studio.run_button.click()

    def completed(outcome):
        if context["phase"] == "stopping":
            log = window.studio.log.toPlainText()
            if (outcome != "CANCELLED" or "Abgebrochen" not in log or "Zeitlimit" in log
                    or window.studio.proc.state() != QProcess.ProcessState.NotRunning
                    or window.progress.passed(details["cancelled_task"], window.course.version)):
                finish(1, "Stop button did not cancel the live worker before timeout")
                return
            details["stop_before_timeout"] = "PASS"
            QTimer.singleShot(0, next_task)
        elif context["phase"] in {"followup", "android-reference"}:
            if outcome != "PASS":
                finish(1, "Normal follow-up grading failed")
                return
            details["next_task_grading"] = "PASS"
            finish(0, "Reference grading complete")
        elif context["phase"] != "done":
            details["unexpected_outcome"] = outcome
            details["worker_log"] = window.studio.log.toPlainText()
            finish(1, "Worker finished before the requested Stop action")

    def ready_to_stop():
        if b"GITDONE_STOP_READY" not in window.studio.output:
            return
        if (window.studio.proc.state() != QProcess.ProcessState.Running
                or not window.studio.stop_button.isEnabled() or window.studio.timer.remainingTime() <= 0):
            finish(1, "No live cancellable worker")
            return
        details["stop_elapsed_ms"] = elapsed.elapsed()
        details["timeout_remaining_ms"] = window.studio.timer.remainingTime()
        context["phase"] = "stopping"
        poll.stop()
        window.studio.stop_button.click()

    def start():
        window.begin_button.click()
        window.studio.graded.connect(completed)
        if current_platform() == "android":
            # Native Android cancellation requires the separate device lifecycle gate.
            context["phase"] = "android-reference"
            details["stop_before_timeout"] = "UNVERIFIED_ANDROID_DEVICE_REQUIRED"
            window.studio.editor.setPlainText(window.tasks.currentData()["reference_solution"])
        else:
            details["cancelled_task"] = window.studio.exercise.id
            context["phase"] = "waiting-worker"
            window.studio.editor.setPlainText(
                'import time\nprint("GITDONE_STOP_READY", flush=True)\ntime.sleep(10)\n')
            elapsed.start()
            poll.start()
        window.studio.run_button.click()

    poll.timeout.connect(ready_to_stop)
    QTimer.singleShot(0, start)
