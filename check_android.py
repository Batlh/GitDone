"""Host contract tests for the Android Qt controller, not JNI/device verification."""
from dataclasses import replace
import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
from time import monotonic, sleep
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from learning_studio.android_controller import AndroidWorker
from learning_studio.curriculum import load_curriculum
from learning_studio.storage import Progress
from studio import Studio

APP = QApplication.instance() or QApplication([])
ROOT = Path(__file__).resolve().parent

class HostBridge:
    """Test double for Binder; executes the real service entry in a host child."""
    def __init__(self, root):
        self.private_root = root
        self.process = None
        self.starts = 0
    def start(self, directory):
        assert self.process is None
        self.starts += 1
        code = "import sys,runpy,threading; sys.path.insert(0,sys.argv[1]); sys.argv=[sys.argv[1]+'/service_entry.py',sys.argv[2]]; entry=runpy.run_path(sys.argv[0],run_name='gitdone_host_controller_double'); entry['main'](); threading.Event().wait()"
        self.process = subprocess.Popen([sys.executable, "-X", "utf8", "-c", code,
            str(ROOT / "android-worker"), str(directory)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 0
    def state(self):
        return 0 if self.process is None else 2 if self.process.poll() is None else 3
    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.kill()
        return 0
    def release(self):
        if self.state() != 3: return -1
        self.process.wait(timeout=1)
        self.process = None
        return 0

class ManualBridge:
    def __init__(self, root): self.private_root, self.value, self.pending = root, 0, False
    def start(self, directory): self.value = 2; return 0
    def state(self): return self.value
    def stop(self): return 0
    def release(self):
        if self.pending: return -1
        self.value = 0
        return 0

class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.bridge = HostBridge(self.root)
        self.worker = AndroidWorker(bridge=self.bridge)
        self.stdout, self.stderr, self.results = bytearray(), bytearray(), []
        self.worker.stdout.connect(self.stdout.extend)
        self.worker.stderr.connect(self.stderr.extend)
        self.worker.finished.connect(lambda code, reason: self.results.append((code, reason)))
    def tearDown(self):
        self.worker.timer.stop()
        if self.bridge.process:
            self.bridge.stop()
            self.bridge.process.wait(timeout=3)
        self.temp.cleanup()
    def wait(self, predicate, timeout=8):
        deadline = monotonic() + timeout
        while not predicate():
            APP.processEvents()
            self.assertLess(monotonic(), deadline)
            sleep(.005)
    def run_code(self, source, value="", timeout=3000, cap=65536):
        self.worker.start(source, value, timeout, cap)
        self.wait(lambda: bool(self.results))
        return self.results[-1]
    def test_utf8_input_and_streams_then_fresh_run(self):
        self.assertEqual(self.run_code("import sys; print(input()); print('Fehler',file=sys.stderr)", "Grüße 中文 😀\n"), (0,"ok"))
        self.assertEqual(self.stdout.decode(), "Grüße 中文 😀\n")
        self.assertEqual(self.stderr.decode(), "Fehler\n")
        self.assertFalse(any(self.worker.root.iterdir()))
        old = self.worker.directory
        self.results.clear(); self.stdout.clear()
        self.assertEqual(self.run_code("print('neu')"), (0,"ok"))
        self.assertNotEqual(old, self.worker.directory)
        self.assertEqual(self.stdout, b"neu\n")
    def test_each_service_uses_its_private_working_directory(self):
        self.worker.start("from pathlib import Path; print(Path.cwd().name)", "", 3000, 100)
        directory = self.worker.directory
        self.wait(lambda:bool(self.results))
        self.assertEqual(self.stdout.decode(), directory.name + "\n")
        self.assertFalse(directory.exists())

    def test_syntax_error(self):
        self.assertEqual(self.run_code("if :"), (1,"error"))
        self.assertIn(b"SyntaxError", self.stderr)
    def test_stop_waits_for_child_exit(self):
        self.worker.start("print('bereit');\nwhile True: pass", "", 5000, 100)
        self.wait(lambda: bool(self.stdout))
        self.worker.stop()
        with self.assertRaises(RuntimeError): self.worker.start("pass", "", 500, 100)
        self.wait(lambda: bool(self.results))
        self.assertEqual(self.results, [(1,"stopped")])
        self.assertIsNone(self.bridge.process)
    def test_timeout(self):
        self.assertEqual(self.run_code("input()"), (1,"error")) # EOF is explicit.
        self.results.clear()
        self.assertEqual(self.run_code("while True: pass", timeout=150), (1,"timeout"))
        self.assertIsNone(self.bridge.process)
    def test_combined_output_limit(self):
        self.assertEqual(self.run_code("import sys; print('1234',end=''); print('abcdef',end='',file=sys.stderr)",cap=8), (1,"output_limit"))
        self.assertEqual(len(self.stdout)+len(self.stderr),8)
    def test_exact_output_cap_is_ok(self):
        self.assertEqual(self.run_code("print('12345678',end='')",cap=8), (0,"ok"))
        self.assertEqual(self.stdout,b"12345678")
    def test_unexpected_death_never_passes(self):
        self.assertEqual(self.run_code("import os; os._exit(0)"), (1,"error"))
    def manual(self):
        self.worker.timer.stop()
        self.worker = AndroidWorker(bridge=ManualBridge(self.root))
        self.worker.finished.connect(lambda code, reason:self.results.append((code,reason)))
        self.worker.start("pass", "", 3000, 100)
        self.worker.timer.stop()
        return self.worker.bridge
    def test_missing_death_ack_blocks_restart_and_keeps_request(self):
        bridge=self.manual()
        self.worker.stop()
        self.worker.stop_deadline=monotonic()-1
        self.worker.poll()
        self.assertEqual(self.results,[(-1,"unavailable")])
        self.assertTrue(self.worker.directory.exists())
        self.assertTrue(self.worker.blocked)
        with self.assertRaises(RuntimeError): self.worker.start("pass","",1000,100)
    def test_release_ack_and_run_id_are_required(self):
        bridge=self.manual(); bridge.value=3; bridge.pending=True
        self.worker.poll()
        self.assertTrue(self.worker.busy)
        self.assertFalse(self.results)
        (self.worker.directory/'status.json').write_text(json.dumps({'run_id':'stale','state':'ok','exit_code':0}))
        bridge.pending=False; self.worker.poll()
        self.assertEqual(self.results,[(1,"error")])
    def test_completion_requires_owned_termination_then_death_and_release(self):
        bridge=self.manual()
        (self.worker.directory/'status.json').write_text(json.dumps({'run_id':self.worker.directory.name,'state':'ok','exit_code':0}))
        self.worker.poll()
        self.assertEqual(self.worker.reason,'completed')
        self.assertTrue(self.worker.busy)
        self.assertFalse(self.results)
        bridge.value=3;bridge.pending=True;self.worker.poll()
        self.assertFalse(self.results)
        bridge.pending=False;self.worker.poll()
        self.assertEqual(self.results,[(0,'ok')])
    def test_unexpected_death_with_committed_result_is_still_failure(self):
        bridge=self.manual()
        (self.worker.directory/'status.json').write_text(json.dumps({'run_id':self.worker.directory.name,'state':'ok','exit_code':0}))
        bridge.value=3;self.worker.poll()
        self.assertEqual(self.results,[(1,'error')])
    def test_changed_terminal_result_after_completion_request_is_rejected(self):
        bridge=self.manual();path=self.worker.directory/'status.json'
        path.write_text(json.dumps({'run_id':self.worker.directory.name,'state':'ok','exit_code':0}))
        self.worker.poll()
        path.write_text(json.dumps({'run_id':self.worker.directory.name,'state':'error','exit_code':1}))
        bridge.value=3;self.worker.poll()
        self.assertEqual(self.results,[(1,'error')])
    def test_shared_gui_service_plan_runs_multiple_cases(self):
        course=load_curriculum()
        exercise=course.exercise(course.modules[0]['exercises'][0])
        exercise=replace(exercise,cases=exercise.cases+exercise.cases)
        progress=Progress(self.root/'progress.sqlite')
        try:
            with patch('studio.current_platform',return_value='android'), patch('learning_studio.adapters.python.current_platform',return_value='android'), patch('learning_studio.android_native.availability',return_value=(True,'')), patch('learning_studio.android_controller.native_bridge',return_value=self.bridge):
                studio=Studio(progress,exercise)
                studio.editor.setPlainText(exercise.solution)
                results=[];studio.graded.connect(results.append)
                studio.run_button.click()
                self.wait(lambda:bool(results),timeout=15)
                self.assertEqual(results,['PASS'])
                self.assertEqual(self.bridge.starts,len(exercise.cases))
                self.assertTrue(progress.passed(exercise.id,exercise.course_version))
                studio.close()
        finally:
            progress.db.close()

if __name__ == '__main__': unittest.main()
