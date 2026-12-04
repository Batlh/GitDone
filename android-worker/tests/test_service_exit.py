"""Guard against running disposable-process lifecycle code in the GUI."""
import unittest
from service_entry import require_android_worker

class ServiceExitTests(unittest.TestCase):
    def test_dedicated_process_matches_private_app_context(self):
        require_android_worker('/data/user/0/io.github.batlh.gitdoneslimqa/files', 'io.github.batlh.gitdoneslimqa:gitdone_worker')
    def test_gui_and_other_app_process_are_rejected(self):
        for process in ('io.github.batlh.gitdoneslimqa', 'other.app:gitdone_worker'):
            with self.assertRaises(RuntimeError):
                require_android_worker('/data/user/0/io.github.batlh.gitdoneslimqa/files', process)
    def test_missing_or_relative_private_context_is_rejected(self):
        for private in ('', 'relative/files', '/data/user/0/app/cache'):
            with self.assertRaises(RuntimeError):
                require_android_worker(private, 'app:gitdone_worker')

if __name__ == '__main__': unittest.main()
