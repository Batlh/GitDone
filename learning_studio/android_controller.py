"""Qt controller for bounded file IPC and native Android process-death acknowledgement."""
import json
from pathlib import Path
import shutil
from time import monotonic
from uuid import uuid4
from PySide6.QtCore import QObject, QTimer, Signal
from .android_native import native_bridge

class AndroidWorker(QObject):
    stdout = Signal(bytes)
    stderr = Signal(bytes)
    finished = Signal(int, str)

    def __init__(self, parent=None, bridge=None):
        super().__init__(parent)
        self.bridge = bridge if bridge is not None else native_bridge()
        self.root = (Path(self.bridge.private_root) / "gitdone-worker").resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.busy = False
        self.blocked = False
        self.directory = None
        self.timer = QTimer(self)
        self.timer.setInterval(25)
        self.timer.timeout.connect(self.poll)

    def start(self, source, value, timeout_ms, output_cap):
        if self.busy or self.blocked or self.bridge.state() != 0:
            raise RuntimeError("Der vorherige Worker ist noch nicht sicher beendet.")
        raw = value.encode("utf-8")
        if len(source.encode("utf-8")) > 16384 or len(raw) > 65536:
            raise ValueError("Quelltext oder Eingabe überschreitet das Android-Limit.")
        if type(output_cap) is not int or not 1 <= output_cap <= 1048576 or timeout_ms <= 0:
            raise ValueError("Ungültige Ausführungslimits.")
        directory = self.root / uuid4().hex
        directory.mkdir()
        request = {"run_id": directory.name, "source": source, "input_cap": 65536, "output_cap": output_cap}
        (directory / "request.json").write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
        (directory / "stdin.bin").write_bytes(raw)
        (directory / "stdin.eof").touch()
        self.directory = directory
        self.output_cap, self.output_used = output_cap, 0
        self.offsets = {"stdout.bin": 0, "stderr.bin": 0}
        self.reason = ""
        self.completion = None
        self.deadline = monotonic() + timeout_ms / 1000
        self.stop_deadline = None
        self.reap_deadline = None
        self.busy = True
        try:
            if self.bridge.start(directory) != 0:
                raise RuntimeError("Android-Service konnte nicht angefordert werden.")
        except Exception:
            # A native error is not proof that no service was created. Keep request and block reuse.
            self.busy = False
            self.blocked = True
            raise
        self.timer.start()

    def stop(self, reason="stopped"):
        if not self.busy or self.reason:
            return
        self.reason = reason
        self.stop_deadline = monotonic() + 5
        try:
            self.bridge.stop()
        except (OSError, RuntimeError):
            pass  # poll must still wait for death; uncertain lifecycle never becomes PASS.

    def drain(self):
        for name, signal in (("stdout.bin", self.stdout), ("stderr.bin", self.stderr)):
            path = self.directory / name
            if not path.exists():
                continue
            with path.open("rb") as stream:
                stream.seek(self.offsets[name])
                data = stream.read(self.output_cap - self.output_used + 1)
            self.offsets[name] += len(data)
            room = self.output_cap - self.output_used
            prefix = data[:room]
            self.output_used += len(prefix)
            if prefix:
                signal.emit(prefix)
            if len(data) > room:
                self.stop("output_limit")

    def terminal(self, pending=False):
        path = self.directory / "status.json"
        if not path.exists():
            return None if pending else (1, "error")
        if path.stat().st_size > 4096:
            return 1, "error"
        status = json.loads(path.read_text(encoding="utf-8"))
        if status.get("run_id") != self.directory.name:
            return 1, "error"
        state = status.get("state")
        code = status.get("exit_code")
        if pending and state == "running":
            return None
        if type(code) is not int or state not in {"ok", "error", "output_limit"}:
            return 1, "error"
        if state == "output_limit":
            return 1, "output_limit"
        return (0, "ok") if state == "ok" and code == 0 else (code or 1, "error")

    def poll(self):
        if not self.busy:
            return
        try:
            self.drain()
            state = self.bridge.state()
            now = monotonic()
            if state == 3:
                # Process is dead. Wait for native unbind/release as well before enabling restart.
                if self.reap_deadline is None:
                    self.reap_deadline = now + 5
                if self.bridge.release() != 0:
                    if now >= self.reap_deadline:
                        self.complete(-1, "unavailable", clean=False)
                    return
                self.drain()
                try:
                    code, reason = self.terminal()
                except (OSError, ValueError):
                    code, reason = 1, "error"
                if self.reason == "completed":
                    if (code, reason) != self.completion:
                        code, reason = 1, "error"
                elif self.reason:
                    code, reason = 1, self.reason
                else:
                    # Even a terminal file is not proof of an authorized exit.
                    code, reason = 1, "error"
                self.complete(code, reason, clean=True)
                return
            if (self.directory / "output.limit").exists():
                self.stop("output_limit")
            if state in {-1, 0, 4}:
                self.stop("start_failed")
            if now >= self.deadline:
                self.stop("timeout")
            if state == 2 and not self.reason:
                terminal = self.terminal(pending=True)
                if terminal is not None:
                    self.completion = terminal
                    self.stop("completed")
            if self.stop_deadline is not None and now >= self.stop_deadline:
                self.complete(-1, "unavailable", clean=False)
        except (OSError, ValueError, RuntimeError):
            self.stop("error")
            if self.stop_deadline is not None and monotonic() >= self.stop_deadline:
                self.complete(-1, "unavailable", clean=False)

    def complete(self, code, reason, clean):
        self.timer.stop()
        self.busy = False
        self.blocked = not clean
        if clean:
            directory = self.directory
            if directory.parent != self.root or directory.resolve() != directory:
                self.blocked = True
                code, reason = -1, "unavailable"
            else:
                try:
                    shutil.rmtree(directory)
                except OSError:
                    pass  # A confirmed dead worker's old directory is never reused.
        self.finished.emit(code, reason)
