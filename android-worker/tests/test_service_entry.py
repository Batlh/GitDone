"""Host tests of same service entry module. No Android lifecycle evidence."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path


class ServiceEntryTests(unittest.TestCase):
    def new_run(self, root, ident, source, cap=4096):
        path = root / ident
        path.mkdir()
        (path / "request.json").write_text(json.dumps({
            "run_id": ident, "source": source, "input_cap": 256, "output_cap": cap
        }), encoding="utf-8")
        (path / "stdin.bin").touch()
        env = os.environ.copy()
        env["PYTHON_SERVICE_ARGUMENT"] = str(path)
        child = subprocess.Popen([sys.executable, "service_entry.py"], env=env,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.addCleanup(self.cleanup_child, child)
        return path, child

    def cleanup_child(self, child):
        if child.poll() is None:
            child.kill()
        child.communicate(timeout=3)

    def wait_for(self, path, expected):
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if path.exists() and expected in path.read_bytes():
                return
            time.sleep(.02)
        self.fail(f"not observed: {expected}")

    def wait_result(self, path, child):
        out, err = child.communicate(timeout=5)
        self.assertEqual(out, b"")
        self.assertEqual(err, b"")
        return json.loads((path / "status.json").read_text(encoding="utf-8"))

    def test_service_input_stdout_stderr_utf8(self):
        with tempfile.TemporaryDirectory() as temp:
            path, child = self.new_run(Path(temp), "a", "import sys\nprint(input('Name? '))\nprint('Ω', file=sys.stderr)")
            self.wait_for(path / "stdout.bin", b"Name? ")
            with (path / "stdin.bin").open("ab") as f:
                # Input may arrive in multiple writes, including a split codepoint.
                f.write("Jörg\n".encode()[:2])
                f.flush()
                time.sleep(.03)
                f.write("Jörg\n".encode()[2:])
            (path / "stdin.eof").touch()
            self.assertEqual(self.wait_result(path, child)["state"], "ok")
            self.assertEqual((path / "stdout.bin").read_text(encoding="utf-8"), "Name? Jörg\n")
            self.assertEqual((path / "stderr.bin").read_text(encoding="utf-8"), "Ω\n")

    def test_service_syntax_error(self):
        with tempfile.TemporaryDirectory() as temp:
            path, child = self.new_run(Path(temp), "a", "if :")
            result = self.wait_result(path, child)
            self.assertEqual(result["state"], "error")
            self.assertIn("SyntaxError", (path / "stderr.bin").read_text(encoding="utf-8"))

    def test_host_controller_abort_and_fresh_service_entry(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path, child = self.new_run(root, "stop", "print('bereit')\nwhile True: pass")
            self.wait_for(path / "stdout.bin", b"bereit")
            child.kill()   # HOST ONLY; Android stopService/death acknowledgment untested.
            child.communicate(timeout=3)
            path, child = self.new_run(root, "restart", "print('neu')")
            self.assertEqual(self.wait_result(path, child)["state"], "ok")
            self.assertEqual((path / "stdout.bin").read_text(encoding="utf-8"), "neu\n")

    def test_host_supervisor_timeout_and_fresh_entry(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path, child = self.new_run(root, "timeout", "print('warte')\ninput()")
            self.wait_for(path / "stdout.bin", b"warte")
            deadline = time.monotonic() + .2
            while child.poll() is None and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertIsNone(child.poll())
            child.kill()  # host test; Android service death and timeout not verified
            child.communicate(timeout=3)
            path, child = self.new_run(root, "restart", "print('erholt')")
            self.assertEqual(self.wait_result(path, child)["state"], "ok")

    def test_output_cap(self):
        with tempfile.TemporaryDirectory() as temp:
            path, child = self.new_run(Path(temp), "cap", "import sys\nprint('a'*80)\nprint('b'*80,file=sys.stderr)", cap=128)
            result = self.wait_result(path, child)
            self.assertEqual(result["state"], "output_limit")
            self.assertEqual(result["output_bytes"], 128)
            self.assertTrue((path / "output.limit").exists())
            self.assertEqual((path / "stdout.bin").stat().st_size+(path / "stderr.bin").stat().st_size, 128)

if __name__ == "__main__":
    unittest.main()
