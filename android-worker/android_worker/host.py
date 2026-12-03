"""Host-only lifecycle reference, not Android code execution and not a sandbox."""
from __future__ import annotations

import os
import queue
import subprocess
import tempfile
import sys
import threading
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class Status(str, Enum):
    OK = "ok"
    ERROR = "error"
    STOPPED = "stopped"
    TIMEOUT = "timeout"
    OUTPUT_LIMIT = "output_limit"
    START_FAILED = "start_failed"


@dataclass(frozen=True)
class Result:
    run_id: int
    status: Status
    stdout: str
    stderr: str
    output_bytes: int
    exit_code: int | None
    elapsed_seconds: float


class HostWorker:
    """Single active run, bounded input/output, fresh child process per run.

    Only trusted learner-authored snippets. This process control does NOT
    prevent filesystem, networking, native libraries, or subprocess use by code.
    Android must implement its own dedicated process and transport adapter.
    """
    def __init__(self, *, timeout: float = 5.0, output_cap: int = 65536,
                 input_cap: int = 65536, source_cap: int = 16384):
        if sys.platform == "android" or hasattr(sys, "getandroidapilevel"):
            raise RuntimeError("HostWorker is not an Android transport")
        if not 0 < timeout <= 300:
            raise ValueError("timeout must be in (0, 300]")
        if not 0 < output_cap <= 1048576 or not 0 < input_cap <= 1048576:
            raise ValueError("input/output cap must be in (0, 1 MiB]")
        if not 0 < source_cap <= 16384:
            raise ValueError("source cap must be in (0, 16384]")
        self.timeout, self.output_cap = timeout, output_cap
        self.input_cap, self.source_cap = input_cap, source_cap
        self._lock = threading.RLock()
        self._done = threading.Event()
        self._done.set()
        self._run_id = 0
        self._result: Result | None = None

    def start(self, source: str) -> int:
        if not isinstance(source, str) or "\x00" in source:
            raise ValueError("source must be a NUL-free str")
        if len(source.encode("utf-8")) > self.source_cap:
            raise ValueError("source cap exceeded")
        with self._lock:
            if not self._done.is_set():
                raise RuntimeError("a run is already active")
            self._run_id += 1
            run_id = self._run_id
            self._done.clear()
            self._result = None
            self._reason: Status | None = None
            self._out, self._err = bytearray(), bytearray()
            self._input_bytes = 0
            self._input_closed = False
            self._input: queue.Queue[bytes | None] = queue.Queue()
            worker = threading.Thread(target=self._supervise, args=(run_id, source),
                                      name=f"gitdone-host-{run_id}", daemon=True)
            worker.start()
            return run_id

    def send_input(self, text: str) -> None:
        """Send exact UTF-8 bytes (add newline for Python input())."""
        if not isinstance(text, str):
            raise TypeError("input must be str")
        data = text.encode("utf-8")
        if not data:
            return
        with self._lock:
            if self._done.is_set() or self._reason is not None or self._input_closed:
                raise RuntimeError("no writable run input")
            if self._input_bytes + len(data) > self.input_cap:
                raise ValueError("input cap exceeded")
            self._input_bytes += len(data)
            self._input.put_nowait(data)

    def close_input(self) -> None:
        with self._lock:
            if not self._done.is_set() and not self._input_closed:
                self._input_closed = True
                self._input.put_nowait(None)

    def stop(self) -> bool:
        with self._lock:
            if self._done.is_set() or self._reason is not None:
                return False
            self._reason = Status.STOPPED
            return True

    def snapshot(self) -> tuple[str, str]:
        """Bounded partial output. Cross-stream ordering is intentionally unspecified."""
        with self._lock:
            if self._run_id == 0:
                return "", ""
            return self._out.decode("utf-8", errors="replace"), self._err.decode("utf-8", errors="replace")

    def wait(self, timeout: float | None = None) -> Result:
        if self._run_id == 0:
            raise RuntimeError("no run started")
        if not self._done.wait(timeout):
            raise TimeoutError("wait expired; run is still active")
        with self._lock:
            assert self._result is not None
            return self._result

    def _read(self, stream, target: bytearray) -> None:
        try:
            while True:
                data = os.read(stream.fileno(), 4096)
                if not data:
                    return
                with self._lock:
                    remaining = self.output_cap - len(self._out) - len(self._err)
                    target.extend(data[:remaining])
                    if len(data) > remaining and self._reason is None:
                        self._reason = Status.OUTPUT_LIMIT
                    if self._reason is Status.OUTPUT_LIMIT:
                        return
        except OSError:
            return

    def _write(self, stream) -> None:
        try:
            while True:
                data = self._input.get()
                if data is None:
                    return
                stream.write(data)
                stream.flush()
        except (OSError, ValueError):
            return
        finally:
            try:
                stream.close()
            except OSError:
                pass

    def _supervise(self, run_id: int, source: str) -> None:
        started = time.monotonic()
        process = None
        workspace = None
        threads: list[threading.Thread] = []
        code = None
        try:
            workspace = tempfile.TemporaryDirectory(prefix="gitdone-host-")
            environment = {key: os.environ[key] for key in ("SystemRoot", "WINDIR") if key in os.environ}
            # -I controls Python configuration only, not OS privileges.
            process = subprocess.Popen(
                [sys.executable, "-I", "-u", "-X", "utf8",
                 str(Path(__file__).with_name("runtime.py").resolve()), source],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                shell=False, env=environment, cwd=workspace.name,
            )
            assert process.stdin and process.stdout and process.stderr
            threads = [
                threading.Thread(target=self._read, args=(process.stdout, self._out), daemon=True),
                threading.Thread(target=self._read, args=(process.stderr, self._err), daemon=True),
                threading.Thread(target=self._write, args=(process.stdin,), daemon=True),
            ]
            for thread in threads:
                thread.start()
            while process.poll() is None:
                with self._lock:
                    if time.monotonic() - started >= self.timeout and self._reason is None:
                        self._reason = Status.TIMEOUT
                    reason = self._reason
                if reason is not None:
                    process.kill()
                    break
                time.sleep(0.01)
            code = process.wait()
        except (OSError, ValueError) as exc:
            with self._lock:
                if self._reason is None:
                    self._reason = Status.START_FAILED
                msg = str(exc).encode("utf-8", errors="replace")
                remaining = self.output_cap - len(self._out) - len(self._err)
                self._err.extend(msg[:remaining])
        finally:
            if process is not None:
                if process.poll() is None:
                    process.kill()
                    code = process.wait()
                # Child exited: send sentinel so idle input thread cannot remain blocked.
                self.close_input()
                for thread in threads:
                    thread.join()
                for stream in (process.stdin, process.stdout, process.stderr):
                    if stream:
                        try:
                            stream.close()
                        except OSError:
                            pass
            if workspace is not None:
                try:
                    workspace.cleanup()
                except OSError:
                    with self._lock:
                        self._reason = Status.START_FAILED
            with self._lock:
                status = self._reason or (Status.OK if code == 0 else Status.ERROR)
                self._result = Result(run_id, status, self._out.decode("utf-8", errors="replace"),
                                      self._err.decode("utf-8", errors="replace"),
                                      len(self._out)+len(self._err), code, time.monotonic()-started)
                self._done.set()
