"""p4a service entry prototype; same-app private files, trusted learner code only.

This module does not start/stop services. Android GUI integration requires a
native controller with verified lifecycle. Test this entry on a host via
python -m android_worker.service PATH; Android uses PYTHON_SERVICE_ARGUMENT.
"""
from __future__ import annotations

import io
import json
import os
import sys
import threading
import time
from pathlib import Path

from .runtime import execute_trusted


def _atomic_json(path: Path, value: dict) -> None:
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)


class _Input(io.TextIOBase):
    def __init__(self, base: Path, cap: int):
        self.base, self.cap = base, cap
        self.offset = 0
        self.pending = bytearray()
        self.eof = False

    @property
    def encoding(self):
        return "utf-8"

    def readable(self):
        return True

    def readline(self, size=-1):
        # Python's input() uses readline(). This is not a general binary stream.
        while True:
            line_end = self.pending.find(b"\n")
            if line_end >= 0:
                raw = bytes(self.pending[:line_end+1])
                del self.pending[:line_end+1]
                return raw.decode("utf-8")
            if self.eof:
                raw = bytes(self.pending)
                self.pending.clear()
                return raw.decode("utf-8")
            with (self.base / "stdin.bin").open("rb") as stream:
                stream.seek(self.offset)
                data = stream.read(min(4096, self.cap + 1 - self.offset))
            self.offset += len(data)
            if self.offset > self.cap:
                raise ValueError("input cap exceeded")
            self.pending.extend(data)
            if not data:
                if (self.base / "stdin.eof").exists():
                    self.eof = True
                else:
                    time.sleep(.02)


class _OutputBudget:
    def __init__(self, base: Path, cap: int):
        self.base, self.cap, self.used = base, cap, 0
        self.exceeded = False
        self.lock = threading.Lock()

    def write(self, path: Path, data: bytes):
        with self.lock:
            n = min(len(data), self.cap - self.used)
            if n:
                with path.open("ab") as stream:
                    stream.write(data[:n])
                self.used += n
            if n != len(data) and not self.exceeded:
                self.exceeded = True
                # Controller observes this marker and stops the service, even
                # if the code continues an accidental endless print loop.
                (self.base / "output.limit").touch()


class _Output(io.TextIOBase):
    def __init__(self, path: Path, budget: _OutputBudget):
        self.path, self.budget = path, budget

    @property
    def encoding(self):
        return "utf-8"

    def writable(self):
        return True

    def write(self, text):
        if not isinstance(text, str):
            raise TypeError("text required")
        self.budget.write(self.path, text.encode("utf-8", errors="replace"))
        return len(text)


def run_service(base: Path) -> int:
    """Run exactly one request. Caller is responsible for disposable process."""
    base = base.resolve(strict=True)
    if sys.platform == "android" or hasattr(sys, "getandroidapilevel"):
        private = os.environ.get("ANDROID_PRIVATE")
        if not private:
            raise RuntimeError("p4a did not supply ANDROID_PRIVATE")
        worker_root = (Path(private) / "gitdone-worker").resolve(strict=True)
        if base.parent != worker_root:
            raise ValueError("run dir must be a direct child of private worker root")
    request_file = base / "request.json"
    if request_file.stat().st_size > 131072:
        raise ValueError("request cap exceeded")
    request = json.loads(request_file.read_text(encoding="utf-8"))
    run_id, source = request["run_id"], request["source"]
    input_cap, output_cap = request["input_cap"], request["output_cap"]
    if not isinstance(run_id, str) or run_id != base.name or not (1 <= len(run_id) <= 64):
        raise ValueError("invalid run ID")
    if not isinstance(source, str) or len(source.encode("utf-8")) > 16384:
        raise ValueError("invalid/oversized source")
    if not all(type(cap) is int and 0 < cap <= 1048576 for cap in (input_cap, output_cap)):
        raise ValueError("invalid stream cap")
    for name in ("stdin.bin", "stdout.bin", "stderr.bin"):
        # Parent creates stdin; worker exclusively creates output files, never reuses.
        if name == "stdin.bin":
            if not (base / name).is_file():
                raise FileNotFoundError(name)
        else:
            (base / name).touch(exist_ok=False)
    budget = _OutputBudget(base, output_cap)
    _atomic_json(base / "status.json", {"run_id": run_id, "state": "running"})
    saved = sys.stdin, sys.stdout, sys.stderr
    previous_directory = Path.cwd()
    try:
        os.chdir(base)
        sys.stdin = _Input(base, input_cap)
        sys.stdout = _Output(base / "stdout.bin", budget)
        sys.stderr = _Output(base / "stderr.bin", budget)
        code = execute_trusted(source)
    finally:
        sys.stdin, sys.stdout, sys.stderr = saved
        os.chdir(previous_directory)
    status = "output_limit" if budget.exceeded else "ok" if code == 0 else "error"
    _atomic_json(base / "status.json", {"run_id": run_id, "state": status,
                                       "exit_code": code, "output_bytes": budget.used})
    return code


def main():
    argument = sys.argv[1] if len(sys.argv) == 2 else os.environ.get("PYTHON_SERVICE_ARGUMENT")
    if not argument:
        raise SystemExit("missing service run directory")
    return run_service(Path(argument))


if __name__ == "__main__":
    raise SystemExit(main())
