"""Transaktionaler Lernstand, getrennt nach Sprache und Aufgabe."""
import sqlite3

class Progress:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        with self.db:
            self.db.execute('CREATE TABLE IF NOT EXISTS exercise (id TEXT PRIMARY KEY, draft TEXT, passed INTEGER)')
            self.db.execute("INSERT OR IGNORE INTO exercise VALUES ('strom', '', 0)")
            # Bestehende Entwürfe der Version 0.1.0 werden übernommen.
            self.db.execute("INSERT OR IGNORE INTO exercise SELECT 'python.conditions.current_monitor', draft, passed FROM exercise WHERE id='strom'")

    def _ensure(self, exercise_id):
        self.db.execute('INSERT OR IGNORE INTO exercise VALUES (?, ?, 0)', (exercise_id, ''))

    def draft(self, exercise_id='python.conditions.current_monitor'):
        with self.db:
            self._ensure(exercise_id)
            return self.db.execute('SELECT draft FROM exercise WHERE id=?', (exercise_id,)).fetchone()[0]

    def save(self, text, exercise_id='python.conditions.current_monitor'):
        with self.db:
            self._ensure(exercise_id)
            self.db.execute('UPDATE exercise SET draft=? WHERE id=?', (text, exercise_id))

    def complete(self, exercise_id='python.conditions.current_monitor'):
        with self.db:
            self._ensure(exercise_id)
            self.db.execute('UPDATE exercise SET passed=1 WHERE id=?', (exercise_id,))

    def passed(self, exercise_id='python.conditions.current_monitor'):
        with self.db:
            self._ensure(exercise_id)
            return bool(self.db.execute('SELECT passed FROM exercise WHERE id=?', (exercise_id,)).fetchone()[0])
