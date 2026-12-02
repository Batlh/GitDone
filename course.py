"""Der erste Offline-Kurs von GitDone."""
import sqlite3

CASES = (
    ("0", "Normalbetrieb"), ("10", "Normalbetrieb"), ("16", "Normalbetrieb"),
    ("16.1", "Überlast"), ("20", "Überlast"), ("20.1", "Abschaltung"),
    ("25", "Abschaltung"),
)

def evaluate(actual, expected):
    return actual.rstrip("\r\n") == expected

class Progress:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        with self.db:
            self.db.execute("CREATE TABLE IF NOT EXISTS exercise (id TEXT PRIMARY KEY, draft TEXT, passed INTEGER)")
            self.db.execute("INSERT OR IGNORE INTO exercise VALUES ('strom', '', 0)")

    def draft(self):
        return self.db.execute("SELECT draft FROM exercise WHERE id='strom'").fetchone()[0]

    def save(self, text):
        with self.db:
            self.db.execute("UPDATE exercise SET draft=? WHERE id='strom'", (text,))

    def complete(self):
        with self.db:
            self.db.execute("UPDATE exercise SET passed=1 WHERE id='strom'")

    def passed(self):
        return bool(self.db.execute("SELECT passed FROM exercise WHERE id='strom'").fetchone()[0])
