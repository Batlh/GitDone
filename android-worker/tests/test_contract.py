import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from android_worker import HostWorker, Status


class WorkerContractTests(unittest.TestCase):
    def wait_for(self, worker, text):
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if text in worker.snapshot()[0]:
                return
            time.sleep(.01)
        self.fail(f"prompt not observed: {text!r}")

    def run_snippet(self, source, **options):
        worker = HostWorker(**options)
        worker.start(source)
        worker.close_input()
        return worker.wait(5)

    def test_input_utf8_and_separate_streams(self):
        worker = HostWorker()
        run_id = worker.start("import sys\nname = input('Name: ')\nprint('Hallo, ' + name)\nprint('Fehler: Ω', file=sys.stderr)")
        self.wait_for(worker, "Name: ")
        worker.send_input("Jörg – 猫\n")
        worker.close_input()
        result = worker.wait(5)
        self.assertEqual(result.run_id, run_id)
        self.assertEqual(result.status, Status.OK)
        self.assertEqual(result.stdout, "Name: Hallo, Jörg – 猫\n")
        self.assertEqual(result.stderr, "Fehler: Ω\n")

    def test_syntax_error_is_stderr(self):
        result = self.run_snippet("if :\n  print(42)")
        self.assertEqual(result.status, Status.ERROR)
        self.assertIn("SyntaxError", result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertNotEqual(result.exit_code, 0)

    def test_stop_and_restart(self):
        worker = HostWorker(timeout=5)
        first = worker.start("print('bereit')\nwhile True:\n    pass")
        self.wait_for(worker, "bereit")
        self.assertTrue(worker.stop())
        result = worker.wait(5)
        self.assertEqual(result.status, Status.STOPPED)
        self.assertIn("bereit", result.stdout)
        self.assertFalse(worker.stop())
        second = worker.start("print('neuer Lauf')")
        worker.close_input()
        result = worker.wait(5)
        self.assertEqual(second, first + 1)
        self.assertEqual(result.status, Status.OK)
        self.assertEqual(result.stdout, "neuer Lauf\n")
        self.assertEqual(result.stderr, "")

    def test_timeout_waiting_for_input_and_restart(self):
        worker = HostWorker(timeout=.5)
        worker.start("print('bereit')\ninput()")
        result = worker.wait(5)
        self.assertEqual(result.status, Status.TIMEOUT)
        worker.start("print('ok')")
        worker.close_input()
        self.assertEqual(worker.wait(5).stdout, "ok\n")

    def test_output_cap_combined_and_restart(self):
        worker = HostWorker(output_cap=128)
        worker.start("import sys\nprint('x'*100)\nprint('y'*100, file=sys.stderr)")
        worker.close_input()
        result = worker.wait(5)
        self.assertEqual(result.status, Status.OUTPUT_LIMIT)
        self.assertEqual(result.output_bytes, 128)
        self.assertLessEqual(len(result.stdout.encode())+len(result.stderr.encode()), 128)
        worker.start("print(42)")
        worker.close_input()
        self.assertEqual(worker.wait(5).status, Status.OK)

    def test_exact_cap_is_not_abort(self):
        result = self.run_snippet("print('x'*8, end='')", output_cap=8)
        self.assertEqual(result.status, Status.OK)
        self.assertEqual(result.output_bytes, 8)

    def test_input_bounds_and_busy(self):
        worker = HostWorker(input_cap=4)
        worker.start("print(input())")
        with self.assertRaises(RuntimeError):
            worker.start("print(1)")
        with self.assertRaises(ValueError):
            worker.send_input("12345")
        worker.send_input("ä\n")
        worker.close_input()
        self.assertEqual(worker.wait(5).stdout, "ä\n")

    def test_parent_environment_is_not_inherited(self):
        marker = "GITDONE_TEST_ENV_MARKER"
        old = os.environ.get(marker)
        os.environ[marker] = "test-marker"
        try:
            result = self.run_snippet(f"import os\nprint(os.environ.get({marker!r}, 'missing'))")
            self.assertEqual(result.status, Status.OK)
            self.assertEqual(result.stdout, "missing\n")
        finally:
            if old is None:
                os.environ.pop(marker, None)
            else:
                os.environ[marker] = old

    def test_fresh_workspaces(self):
        source = "from pathlib import Path\nprint(Path('created.txt').exists())\nPath('created.txt').write_text('test')"
        first = self.run_snippet(source)
        second = self.run_snippet(source)
        self.assertEqual(first.stdout, "False\n")
        self.assertEqual(second.stdout, "False\n")

    def test_cli_real_entry_point(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "lesson.py"
            source.write_text("print('Spannung:', input(), 'V')", encoding="utf-8")
            result = subprocess.run([sys.executable, "-m", "android_worker", str(source),
                                     "--input", "230\n"], capture_output=True, text=True, timeout=8)
            self.assertEqual(result.returncode, 0, result.stderr)
            doc = json.loads(result.stdout)
            self.assertEqual(doc["status"], "ok")
            self.assertEqual(doc["stdout"], "Spannung: 230 V\n")


if __name__ == "__main__":
    unittest.main()
