"""Transaktionaler Lernstand, getrennt nach Sprache und Aufgabe."""
import sqlite3
from datetime import datetime, timezone
from uuid import uuid4
from .assessment import decide, due_for_review

class Progress:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        with self.db:
            self.db.execute('CREATE TABLE IF NOT EXISTS exercise (id TEXT PRIMARY KEY, draft TEXT, passed INTEGER)')
            self.db.execute("INSERT OR IGNORE INTO exercise VALUES ('strom', '', 0)")
            # Bestehende Entwürfe der Version 0.1.0 werden übernommen.
            self.db.execute("INSERT OR IGNORE INTO exercise SELECT 'python.conditions.current_monitor', draft, passed FROM exercise WHERE id='strom'")
            self.db.execute("CREATE TABLE IF NOT EXISTS learning_seen (course TEXT, version TEXT, item TEXT, PRIMARY KEY(course, version, item))")
            self.db.execute("CREATE TABLE IF NOT EXISTS learning_state (course TEXT, version TEXT, module TEXT, state TEXT, confirmed TEXT, retest INTEGER DEFAULT 0, PRIMARY KEY(course, version, module))")
            self.db.execute("CREATE TABLE IF NOT EXISTS learning_attempt (id TEXT PRIMARY KEY, course TEXT, version TEXT, module TEXT, item TEXT, question TEXT, source TEXT, fresh INTEGER, hints INTEGER DEFAULT 0, solution INTEGER DEFAULT 0, outcome TEXT, concept INTEGER, created TEXT)")
            self.db.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")
            self.db.execute("CREATE TABLE IF NOT EXISTS course_owner (course TEXT PRIMARY KEY, language TEXT NOT NULL)")
            owners_migrated = self.db.execute("SELECT 1 FROM settings WHERE key='course-owners-v1'").fetchone()
            if owners_migrated is None:
                # Earlier application versions had only the bundled Python module.
                for table in ("learning_attempt", "learning_state", "learning_seen"):
                    self.db.execute(f"INSERT OR IGNORE INTO course_owner SELECT DISTINCT course,'python' FROM {table}")
                self.db.execute("INSERT INTO settings VALUES ('course-owners-v1','1')")

            migrated = self.db.execute("SELECT 1 FROM settings WHERE key='versioned-completion'").fetchone()
            if migrated is None:
                self.db.execute("""INSERT INTO exercise (id,draft,passed)
                    SELECT version || ':' || item, '', 1 FROM learning_attempt WHERE outcome='PASS'
                    ON CONFLICT(id) DO UPDATE SET passed=1""")
                self.db.execute("INSERT INTO settings VALUES ('versioned-completion','1')")



    def _ensure(self, exercise_id):
        self.db.execute('INSERT OR IGNORE INTO exercise VALUES (?, ?, 0)', (exercise_id, ''))

    def draft(self, exercise_id='python.conditions.current_monitor', default=''):
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO exercise VALUES (?, ?, 0)', (exercise_id, default))
            return self.db.execute('SELECT draft FROM exercise WHERE id=?', (exercise_id,)).fetchone()[0]

    def save(self, text, exercise_id='python.conditions.current_monitor'):
        with self.db:
            self._ensure(exercise_id)
            self.db.execute('UPDATE exercise SET draft=? WHERE id=?', (text, exercise_id))

    def complete(self, exercise_id='python.conditions.current_monitor', version=None):
        if version is not None:
            exercise_id = f"{version}:{exercise_id}"
        with self.db:
            self._ensure(exercise_id)
            self.db.execute('UPDATE exercise SET passed=1 WHERE id=?', (exercise_id,))

    def passed(self, exercise_id='python.conditions.current_monitor', version=None):
        if version is not None:
            exercise_id = f"{version}:{exercise_id}"
        with self.db:
            self._ensure(exercise_id)
            return bool(self.db.execute('SELECT passed FROM exercise WHERE id=?', (exercise_id,)).fetchone()[0])

    def setting(self, key, default=None):
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row[0] if row else default

    def set_setting(self, key, value):
        with self.db:
            self.db.execute("INSERT INTO settings VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))

    def _check_owner(self, course):
        row = self.db.execute("SELECT language FROM course_owner WHERE course=?", (course.id,)).fetchone()
        if row is not None and row[0] != course.language:
            raise ValueError("Diese Kurs-ID ist einem anderen Sprachmodul zugeordnet.")

    def _bind_owner(self, course):
        self._check_owner(course)
        self.db.execute("INSERT OR IGNORE INTO course_owner VALUES (?,?)", (course.id,course.language))

    def seen(self, course, item):
        self._check_owner(course)
        return self.db.execute("SELECT 1 FROM learning_seen WHERE course=? AND version=? AND item=?", (course.id, course.version, item)).fetchone() is not None

    def expose(self, course, items):
        with self.db:
            self._bind_owner(course)
            self.db.executemany("INSERT OR IGNORE INTO learning_seen VALUES (?, ?, ?)", [(course.id, course.version, item) for item in items])

    def begin_attempt(self, course, module_id, task, question=None):
        attempt = str(uuid4())
        items = [task.id] + ([question["id"]] if question else [])
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self._bind_owner(course)
            fresh = all(not self.seen(course, item) for item in items)
            self.db.execute("INSERT INTO learning_attempt (id,course,version,module,item,question,source,fresh,created) VALUES (?,?,?,?,?,?,?,?,?)",
                            (attempt,course.id,course.version,module_id,task.id,question["id"] if question else None,task.role,int(fresh),datetime.now(timezone.utc).isoformat()))
            self.db.executemany("INSERT OR IGNORE INTO learning_seen VALUES (?, ?, ?)", [(course.id, course.version, item) for item in items])
        return attempt

    def help_used(self, attempt, solution=False):
        with self.db:
            self.db.execute("UPDATE learning_attempt SET hints=hints+?, solution=MAX(solution,?) WHERE id=? AND outcome IS NULL",
                            (int(not solution),int(solution),attempt))

    def state(self, course, module_id):
        self._check_owner(course)
        row = self.db.execute("SELECT state FROM learning_state WHERE course=? AND version=? AND module=?", (course.id,course.version,module_id)).fetchone()
        return row[0] if row else "NEW"

    def states(self, course):
        self._check_owner(course)
        result = {}
        today = datetime.now(timezone.utc).date()
        for module, state, confirmed in self.db.execute("SELECT module,state,confirmed FROM learning_state WHERE course=? AND version=?", (course.id,course.version)):
            if confirmed and due_for_review(state, datetime.fromisoformat(confirmed).date(), today):
                state = "REVIEW"
            result[module] = state
        return result

    def finish_attempt(self, attempt, outcome, concept=None):
        if outcome not in {"PASS","FAIL","CANCELLED","UNAVAILABLE"}:
            raise ValueError("Unbekanntes Ergebnis")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT course,version,module,source,fresh,hints,solution,outcome FROM learning_attempt WHERE id=?", (attempt,)).fetchone()
            if row is None:
                raise ValueError("Unbekannter Versuch")
            if row[7] is not None:
                return
            course, version, module, source, fresh, hints, solution, _ = row
            previous = self.db.execute("SELECT state,confirmed FROM learning_state WHERE course=? AND version=? AND module=?", (course,version,module)).fetchone()
            old_state, confirmed = previous if previous else ("NEW", None)
            state = decide(old_state,source,concept,outcome,bool(fresh),bool(hints or solution))
            if outcome == "PASS" and concept is True and fresh and not hints and not solution and source != "practice":
                confirmed = datetime.now(timezone.utc).isoformat()
            self.db.execute("UPDATE learning_attempt SET outcome=?,concept=? WHERE id=?", (outcome,concept,attempt))
            self.db.execute("INSERT INTO learning_state VALUES (?,?,?,?,?,?) ON CONFLICT(course,version,module) DO UPDATE SET state=excluded.state,confirmed=excluded.confirmed,retest=excluded.retest",
                            (course,version,module,state,confirmed,int(outcome in {"CANCELLED","UNAVAILABLE"})))

    def skip_module(self, course, module_id):
        with self.db:
            self._bind_owner(course)
            self.db.execute("INSERT INTO learning_state VALUES (?,?,?,?,NULL,0) ON CONFLICT(course,version,module) DO UPDATE SET state=excluded.state",
                            (course.id,course.version,module_id,"MANUAL_SKIP"))

    def start_learning(self, course, module_id):
        with self.db:
            self._bind_owner(course)
            self.db.execute("INSERT OR IGNORE INTO learning_state VALUES (?,?,?,'LEARNING',NULL,0)",
                            (course.id, course.version, module_id))
