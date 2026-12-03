"""Offline-Lernoberfläche mit Kursauswahl und optionaler Einstufung."""
from html import escape
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QPushButton,
                               QSplitter, QTextBrowser, QVBoxLayout, QWidget)
from .assessment import route
from .curriculum import load_curriculum
from studio import Studio

STATE_LABELS = {
    "NEW": "Neu", "LEARNING": "In Übung", "PLACED": "Vorkenntnisse vorläufig bestätigt",
    "MASTERED": "Lernprüfung bestanden", "REVIEW": "Wiederholung empfohlen",
    "MANUAL_SKIP": "Manuell übersprungen",
}
ROLE_LABELS = {"practice": "Üben", "checkpoint": "Lernprüfung",
               "placement": "Vorkenntnisse prüfen", "review": "Wiederholen"}


class LearningWindow(QWidget):
    def __init__(self, progress, curriculum=None):
        super().__init__()
        self.progress = progress
        self.course = curriculum or load_curriculum()
        self.active_attempt = None
        self.question = None
        self.question_answer = None
        self.hint_index = 0
        self.setWindowTitle("GitDone · Learning Studio")
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(self.course.title))
        self.welcome = QWidget()
        welcome_layout = QVBoxLayout(self.welcome)
        intro = QLabel("Beginne ohne Vorkenntnisse oder prüfe dein Wissen mit einer Frage und einer "
                       "Codeaufgabe pro Modul. Du kannst Module jederzeit selbst auswählen. "
                       "Entwürfe und Lernstand werden auf diesem Gerät gespeichert.")
        intro.setWordWrap(True)
        welcome_layout.addWidget(intro)
        self.begin_button = QPushButton("Von Null beginnen")
        self.assessment_button = QPushButton("Vorkenntnisse prüfen")
        welcome_layout.addWidget(self.begin_button)
        welcome_layout.addWidget(self.assessment_button)
        layout.addWidget(self.welcome)
        self.study = QWidget()
        study_layout = QVBoxLayout(self.study)
        navigation = QHBoxLayout()
        self.modules = QComboBox()
        self.roles = QComboBox()
        self.tasks = QComboBox()
        for role, label in ROLE_LABELS.items():
            self.roles.addItem(label, role)
        navigation.addWidget(self.modules)
        navigation.addWidget(self.roles)
        navigation.addWidget(self.tasks)
        study_layout.addLayout(navigation)
        self.recommend_button = QPushButton("Empfohlenen Lernschritt öffnen")
        self.skip_button = QPushButton("Modul manuell überspringen")
        buttons = QHBoxLayout()
        buttons.addWidget(self.recommend_button)
        buttons.addWidget(self.skip_button)
        study_layout.addLayout(buttons)
        self.state_label = QLabel()
        self.state_label.setWordWrap(True)
        study_layout.addWidget(self.state_label)
        self.lessons = QTextBrowser()
        self.lessons.setOpenExternalLinks(False)
        self.example_selector = QComboBox()
        self.example_button = QPushButton("Beispiel im Editor öffnen")
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.addWidget(self.lessons)
        left_layout.addWidget(self.example_selector)
        left_layout.addWidget(self.example_button)
        self.material = left
        self.studio = Studio(progress)
        self.studio.before_start = self.before_start
        self.studio.graded.connect(self.finished)
        splitter = QSplitter()
        splitter.addWidget(left)
        right = QWidget()
        right_layout = QVBoxLayout(right)
        self.question_label = QLabel()
        self.question_label.setWordWrap(True)
        self.answers = QComboBox()
        right_layout.addWidget(self.question_label)
        right_layout.addWidget(self.answers)
        right_layout.addWidget(self.studio)
        help_buttons = QHBoxLayout()
        self.hint_button = QPushButton("Nächsten Hinweis zeigen")
        self.solution_button = QPushButton("Lösung zeigen")
        help_buttons.addWidget(self.hint_button)
        help_buttons.addWidget(self.solution_button)
        right_layout.addLayout(help_buttons)
        splitter.addWidget(right)
        splitter.setStretchFactor(1, 2)
        study_layout.addWidget(splitter)
        layout.addWidget(self.study)
        self.study.hide()
        self.begin_button.clicked.connect(lambda: self.start_mode("beginner"))
        self.assessment_button.clicked.connect(lambda: self.start_mode("assessment"))
        self.modules.currentIndexChanged.connect(self.load_module)
        self.roles.currentIndexChanged.connect(self.load_tasks)
        self.tasks.currentIndexChanged.connect(self.show_task)
        self.recommend_button.clicked.connect(self.recommend)
        self.skip_button.clicked.connect(self.skip)
        self.hint_button.clicked.connect(self.hint)
        self.solution_button.clicked.connect(self.solution)
        self.example_button.clicked.connect(self.example)
        mode = progress.setting("learning-mode:" + self.course.id)
        if mode:
            self.start_mode(mode)

    @property
    def module(self):
        return self.course.modules[self.modules.currentIndex()]

    def start_mode(self, mode):
        self.assessing = mode == "assessment"
        self.progress.set_setting("learning-mode:" + self.course.id, mode)
        self.roles.blockSignals(True)
        self.roles.setCurrentIndex(self.roles.findData("placement" if mode == "assessment" else "practice"))
        self.roles.blockSignals(False)
        self.modules.blockSignals(True)
        self.modules.clear()
        for module in self.course.modules:
            self.modules.addItem(module["title"], module["id"])
        target = route(list(self.course.modules), self.progress.states(self.course))
        index = self.modules.findData(target)
        self.modules.setCurrentIndex(max(0, index))
        self.modules.blockSignals(False)
        self.welcome.hide()
        self.study.show()
        self.load_module()

    def load_module(self, *args):
        if self.modules.currentIndex() < 0:
            return
        self.example_selector.clear()
        for lesson in self.module["lessons"]:
            self.example_selector.addItem(lesson["title"])
        self.load_tasks()

    def load_tasks(self, *args):
        if self.modules.currentIndex() < 0:
            return
        role = self.roles.currentData()
        if role != "placement":
            self.assessing = False
        self.tasks.blockSignals(True)
        self.tasks.clear()
        for item in self.module["exercises"]:
            if item["role"] == role:
                self.tasks.addItem(item["title"], item)
        self.tasks.blockSignals(False)
        self.show_task()

    def show_task(self, *args):
        data = self.tasks.currentData()
        if data:
            self.present(self.course.exercise(data))

    def present(self, exercise):
        self.studio.set_exercise(exercise)
        self.studio.hide_details = exercise.role == "placement"
        self.hint_index = 0
        self.question = None
        self.answers.blockSignals(True)
        self.answers.clear()
        if exercise.role != "practice":
            candidates = [self.module["placement_question"], self.module["retest_question"]]
            self.question = next((q for q in candidates if not self.progress.seen(self.course, q["id"])), candidates[-1])
            self.question_label.setText(self.question["prompt"])
            self.answers.addItem("Antwort auswählen", None)
            for i, answer in enumerate(self.question["choices"]):
                self.answers.addItem(answer, i)
        self.answers.blockSignals(False)
        self.question_label.setVisible(self.question is not None)
        self.answers.setVisible(self.question is not None)
        self.material.setVisible(exercise.role == "practice")
        if exercise.role == "practice":
            self.progress.start_learning(self.course, self.module["id"])
            sections = []
            for lesson in self.module["lessons"]:
                example = lesson["example"]
                sections.append(f"<h3>{escape(lesson['title'])}</h3><p>{escape(lesson['explanation'])}</p>"
                                f"<pre>{escape(example['source'])}</pre><p>Ausgabe</p><pre>{escape(example['stdout'])}</pre>")
            self.lessons.setHtml("".join(sections))
            placement = next(item for item in self.module["exercises"] if item["role"] == "placement")
            self.progress.expose(self.course, [placement["id"], self.module["placement_question"]["id"]])
        self.active_attempt = self.progress.begin_attempt(self.course, self.module["id"], exercise, self.question)
        self.set_busy(False)
        self.refresh_state()

    def set_busy(self, busy):
        for widget in (self.modules, self.roles, self.tasks, self.recommend_button,
                       self.skip_button, self.example_button, self.example_selector, self.answers):
            widget.setEnabled(not busy)
        exercise = self.studio.exercise
        self.hint_button.setEnabled(not busy and exercise.role != "placement" and self.hint_index < len(exercise.hints))
        self.solution_button.setEnabled(not busy and exercise.role != "placement" and bool(exercise.solution))

    def ensure_attempt(self):
        if self.active_attempt is None:
            self.active_attempt = self.progress.begin_attempt(self.course, self.module["id"],
                                                              self.studio.exercise, self.question)

    def before_start(self):
        if self.question and self.answers.currentData() is None:
            self.studio.log.setPlainText("Wähle zuerst eine Antwort auf die Verständnisfrage.")
            return False
        self.ensure_attempt()
        self.question_answer = (self.answers.currentData() == self.question["correct"]) if self.question else None
        self.set_busy(True)
        return True

    def finished(self, outcome):
        self.progress.finish_attempt(self.active_attempt, outcome, self.question_answer)
        if self.studio.exercise.role == "placement" and (outcome != "PASS" or not self.question_answer):
            self.assessing = False
            self.progress.set_setting("learning-mode:" + self.course.id, "beginner")
        self.active_attempt = None
        if self.studio.exercise.role == "placement":
            messages = {"PASS": "Die Codeaufgabe ist richtig.", "FAIL": "Die Codeaufgabe braucht noch Übung.",
                        "CANCELLED": "Prüfung abgebrochen.", "UNAVAILABLE": "Die Ausführung ist derzeit nicht verfügbar."}
            self.studio.log.setPlainText(messages[outcome])
        if self.question:
            self.studio.log.appendPlainText("Verständnisfrage: " + ("richtig" if self.question_answer else "erneut üben"))
            self.studio.log.appendPlainText(self.question["explanation"])
        state = self.progress.state(self.course, self.module["id"])
        if outcome == "PASS" and self.question_answer and state == "REVIEW":
            self.studio.log.appendPlainText("Für einen unabhängigen Lernnachweis brauchst du eine frische Aufgabe und Frage ohne Hilfen.")
        self.refresh_state()
        self.set_busy(False)

    def refresh_state(self):
        state = self.progress.states(self.course).get(self.module["id"], "NEW")
        target = route(list(self.course.modules), self.progress.states(self.course))
        next_title = next((m["title"] for m in self.course.modules if m["id"] == target), "Wiederholung nach Bedarf")
        self.state_label.setText(f"{STATE_LABELS[state]}\nEmpfehlung: {next_title}")

    def recommend(self):
        states = self.progress.states(self.course)
        target = route(list(self.course.modules), states)
        if target is None:
            self.state_label.setText("Alle Module wurden vorläufig bestätigt oder geprüft. Du kannst sie jederzeit wiederholen.")
            return
        module = next(m for m in self.course.modules if m["id"] == target)
        practiced = all(self.progress.passed(item["id"], self.course.version) for item in module["exercises"] if item["role"] == "practice")
        role = "checkpoint" if practiced else "practice"
        if states.get(target) == "REVIEW" and practiced:
            role = "review"
        if self.assessing:
            role = "placement"
        self.roles.blockSignals(True)
        self.roles.setCurrentIndex(self.roles.findData(role))
        self.roles.blockSignals(False)
        self.modules.blockSignals(True)
        self.modules.setCurrentIndex(self.modules.findData(target))
        self.modules.blockSignals(False)
        self.load_module()

    def skip(self):
        self.progress.skip_module(self.course, self.module["id"])
        if self.modules.currentIndex() + 1 < self.modules.count():
            self.modules.setCurrentIndex(self.modules.currentIndex() + 1)
        else:
            self.refresh_state()

    def hint(self):
        self.ensure_attempt()
        exercise = self.studio.exercise
        if self.hint_index < len(exercise.hints):
            self.progress.help_used(self.active_attempt)
            self.studio.log.appendPlainText(exercise.hints[self.hint_index])
            self.hint_index += 1
            self.set_busy(False)

    def solution(self):
        self.ensure_attempt()
        self.progress.help_used(self.active_attempt, solution=True)
        self.studio.log.appendPlainText("Mögliche Lösung\n" + self.studio.exercise.solution)

    def example(self):
        self.present(self.course.example(self.module["lessons"][self.example_selector.currentIndex()]))

    def closeEvent(self, event):
        self.studio.close()
        super().closeEvent(event)
