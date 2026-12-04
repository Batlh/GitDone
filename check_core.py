"""Regressionen für Migration und weitere Sprachmodule."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from learning_studio.languages import Command, Languages, PythonLanguage
from learning_studio.storage import Progress

class CoreTests(unittest.TestCase):
    def test_third_party_notices_are_strict_utf8(self):
        notices = Path(__file__).resolve().with_name('THIRD_PARTY_NOTICES.md')
        text = notices.read_bytes().decode('utf-8', errors='strict')
        self.assertNotIn('\ufffd', text)

    def test_existing_progress_and_separate_exercises(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'progress.sqlite'
            old = sqlite3.connect(path)
            old.execute('CREATE TABLE exercise (id TEXT PRIMARY KEY, draft TEXT, passed INTEGER)')
            old.execute("INSERT INTO exercise VALUES ('strom', 'mein Entwurf', 1)")
            old.commit()
            old.close()
            progress = Progress(path)
            self.assertEqual(progress.draft(), 'mein Entwurf')
            self.assertTrue(progress.passed())
            progress.save('anderer Code', 'javascript.hello')
            self.assertFalse(progress.passed('javascript.hello'))
            self.assertEqual(progress.draft(), 'mein Entwurf')
            progress.save('neuer Python-Code')
            progress.db.close()
            reopened = Progress(path)
            self.assertEqual(reopened.draft(), 'neuer Python-Code')
            self.assertEqual(reopened.draft('javascript.hello'), 'anderer Code')
            reopened.db.close()

    def test_language_modules(self):
        class JavaScript:
            id = 'javascript'
            name = 'JavaScript'
            def prepare(self, source, workspace):
                script = workspace / 'main.js'
                script.write_text(source, encoding='utf-8')
                return Command('node', (str(script),))
        modules = Languages()
        modules.register(PythonLanguage())
        modules.register(JavaScript())
        with tempfile.TemporaryDirectory() as folder:
            workspace = Path(folder)
            command = modules.get('javascript').prepare('console.log(1)', workspace)
            self.assertEqual(command.executable, 'node')
            self.assertEqual((workspace / 'main.js').read_text(), 'console.log(1)')
        with self.assertRaises(ValueError):
            modules.register(JavaScript())
        with self.assertRaises(ValueError):
            modules.get('rust')

if __name__ == '__main__':
    unittest.main()
