"""Responsive Qt-Oberfläche für registrierte Sprachmodule und lokale Lernpfade."""
from functools import partial
from html import escape
import json
from pathlib import Path
from PySide6.QtCore import QEvent, QTimer, Qt
from PySide6.QtGui import QFont, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QBoxLayout, QComboBox, QFormLayout, QFrame,
    QGridLayout, QHBoxLayout, QLabel, QProgressBar, QScrollArea, QSizePolicy,
    QSpinBox, QSplitter, QStackedWidget, QTabWidget, QTextBrowser, QVBoxLayout, QWidget)
from .assessment import route
from .curriculum import load_curriculum
from .languages import LANGUAGES, current_platform
from .desktop_widgets import TextButton as QPushButton
from studio import Studio

ROOT = Path(__file__).resolve().parents[1]
STATE_LABELS = {
    "NEW": "Neu", "LEARNING": "In Übung", "PLACED": "Vorkenntnisse vorläufig bestätigt",
    "MASTERED": "Lernprüfung bestanden", "REVIEW": "Wiederholung empfohlen",
    "MANUAL_SKIP": "Manuell übersprungen",
}
ROLE_LABELS = {"practice": "Üben", "checkpoint": "Lernprüfung",
               "placement": "Vorkenntnisse prüfen", "review": "Wiederholen"}


class LearningWindow(QWidget):
    def __init__(self, progress, curriculum=None, registry=LANGUAGES):
        super().__init__()
        self.progress = progress
        self.registry = registry
        self.catalog = registry.course_manifests()
        if not self.catalog:
            raise ValueError("Es ist kein gebündelter Kurs registriert.")
        selected_id = curriculum.id if curriculum else progress.setting("selected-course", self.catalog[0].id)
        manifest = next((item for item in self.catalog if item.id == selected_id), self.catalog[0])
        self.course = curriculum or load_curriculum(manifest=manifest)
        self.active_attempt = None
        self.question = None
        self.question_answer = None
        self.hint_index = 0
        self.assessing = False
        self._compact = None
        self._cards = []
        self.tokens = json.loads((ROOT / "assets/design-tokens.json").read_text(encoding="utf-8"))
        self.setWindowTitle("GitDone · Learning Studio")
        self.setWindowIcon(QIcon(str(ROOT / "assets/icon/gitdone-256.png")))
        QApplication.instance().setWindowIcon(self.windowIcon())
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(12)
        self.header_layout = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        brand = QHBoxLayout()
        icon = QLabel()
        icon.setPixmap(QPixmap(str(ROOT / "assets/icon/gitdone-128.png")).scaled(36, 36, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        brand.addWidget(icon)
        brand_name = QLabel("GitDone")
        brand_name.setObjectName("brandName")
        brand.addWidget(brand_name)
        brand.addStretch()
        self.header_layout.addLayout(brand, 1)
        self.course_selector = QComboBox()
        self.course_selector.setAccessibleName("Sprachmodul und Kurs")
        self.course_selector.setToolTip("Sprachmodul und Kurs wählen")
        for item in self.catalog:
            self.course_selector.addItem(f"{registry.get(item.language).name} · {item.title}", item.id)
        self.course_selector.setCurrentIndex(self.course_selector.findData(self.course.id))
        self.course_selector.setMinimumWidth(0)
        self.course_selector.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.header_layout.addWidget(self.course_selector, 2)
        layout.addLayout(self.header_layout)
        self.course_title = QLabel(self.course_selector.currentText())
        self.course_title.setWordWrap(True)
        self.course_title.setTextFormat(Qt.TextFormat.PlainText)
        self.course_title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        layout.addWidget(self.course_title)
        self.course_selector.currentTextChanged.connect(self.course_title.setText)
        self.body = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.navigation = QWidget()
        self.nav_layout = QGridLayout(self.navigation)
        self.nav_layout.setContentsMargins(0, 0, 0, 0)
        self.nav_buttons = {}
        for page, title in (("dashboard", "Übersicht"), ("study", "Kurs"), ("progress", "Fortschritt"), ("settings", "Einstellungen")):
            button = QPushButton(title)
            button.setProperty("navigation", True)
            button.clicked.connect(partial(self.open_page, page))
            self.nav_layout.addWidget(button, len(self.nav_buttons), 0)
            self.nav_buttons[page] = button
        self.nav_layout.setRowStretch(4, 1)
        self.body.addWidget(self.navigation)
        self.stack = QStackedWidget()
        self.stack.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.body.addWidget(self.stack, 1)
        layout.addLayout(self.body, 1)
        self.welcome = QWidget()
        welcome_layout = QVBoxLayout(self.welcome)
        self.dashboard_title = QLabel("Dein Lernpfad")
        self.dashboard_title.setObjectName("pageTitle")
        welcome_layout.addWidget(self.dashboard_title)
        self.progress_bar = QProgressBar()
        welcome_layout.addWidget(self.progress_bar)
        self.progress_summary = QLabel()
        self.progress_summary.setWordWrap(True)
        welcome_layout.addWidget(self.progress_summary)
        intro = QLabel("Lerne offline in deinem Tempo. Entwürfe und Lernstand bleiben auf diesem Gerät.")
        intro.setWordWrap(True)
        welcome_layout.addWidget(intro)
        self.start_choice = QWidget()
        self.start_choice_layout = QBoxLayout(QBoxLayout.Direction.LeftToRight, self.start_choice)
        self.start_choice_layout.setContentsMargins(0, 0, 0, 0)
        self.begin_button = QPushButton("Von Null beginnen")
        self.begin_button.setObjectName("primaryAction")
        self.assessment_button = QPushButton("Vorkenntnisse prüfen")
        self.start_choice_layout.addWidget(self.begin_button)
        self.start_choice_layout.addWidget(self.assessment_button)
        welcome_layout.addWidget(self.start_choice)
        self.resume_button = QPushButton("Lernen fortsetzen")
        self.resume_button.setObjectName("primaryAction")
        welcome_layout.addWidget(self.resume_button)
        self.card_grid = QGridLayout()
        self.card_grid.setSpacing(12)
        welcome_layout.addLayout(self.card_grid)
        welcome_layout.addStretch()
        self.dashboard_scroll = QScrollArea()
        self.dashboard_scroll.setWidgetResizable(True)
        self.dashboard_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.dashboard_scroll.setWidget(self.welcome)
        self.dashboard_scroll.viewport().installEventFilter(self)
        self.stack.addWidget(self.dashboard_scroll)
        self.study = QWidget()
        study_layout = QVBoxLayout(self.study)
        study_layout.setContentsMargins(0, 0, 0, 0)
        self.selector_toggle = QPushButton("Kurs und Aufgabe wählen")
        self.selector_toggle.setCheckable(True)
        study_layout.addWidget(self.selector_toggle)
        self.selector_panel = QWidget()
        selectors = QVBoxLayout(self.selector_panel)
        selectors.setContentsMargins(0, 0, 0, 0)
        self.selection_layout = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.modules, self.roles, self.tasks = QComboBox(), QComboBox(), QComboBox()
        for widget, label in ((self.modules, "Modul"), (self.roles, "Übungsart"), (self.tasks, "Aufgabe")):
            widget.setAccessibleName(label)
            widget.setMinimumWidth(0)
            widget.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            self.selection_layout.addWidget(widget)
        for role, label in ROLE_LABELS.items():
            self.roles.addItem(label, role)
        selectors.addLayout(self.selection_layout)
        self.recommend_button = QPushButton("Empfohlenen Lernschritt öffnen")
        self.skip_button = QPushButton("Modul manuell überspringen")
        self.action_layout = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.action_layout.addWidget(self.recommend_button)
        self.action_layout.addWidget(self.skip_button)
        selectors.addLayout(self.action_layout)
        study_layout.addWidget(self.selector_panel)
        self.state_label = QLabel()
        self.state_label.setWordWrap(True)
        self.state_label.setObjectName("secondaryText")
        study_layout.addWidget(self.state_label)
        self.material = QWidget()
        left_layout = QVBoxLayout(self.material)
        left_layout.setContentsMargins(0, 0, 0, 0)
        self.lessons = QTextBrowser()
        self.lessons.setMinimumSize(0, 0)
        self.lessons.setOpenExternalLinks(False)
        self.example_selector = QComboBox()
        self.example_selector.setMinimumWidth(0)
        self.example_selector.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.example_selector.setAccessibleName("Lernbeispiel")
        self.example_button = QPushButton("Beispiel im Editor öffnen")
        left_layout.addWidget(self.lessons)
        left_layout.addWidget(self.example_selector)
        left_layout.addWidget(self.example_button)
        first = self.course.exercise(self.course.modules[0]["exercises"][0])
        self.studio = Studio(progress, first, registry=registry)
        self.studio.before_start = self.before_start
        self.studio.graded.connect(self.finished)
        self.editor_panel = QWidget()
        right_layout = QVBoxLayout(self.editor_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        self.question_label = QLabel()
        self.question_label.setWordWrap(True)
        self.answers = QComboBox()
        self.answers.setMinimumWidth(0)
        self.answers.setAccessibleName("Antwort auf die Verständnisfrage")
        right_layout.addWidget(self.question_label)
        right_layout.addWidget(self.answers)
        right_layout.addWidget(self.studio)
        self.help_layout = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.hint_button = QPushButton("Hinweis zeigen")
        self.solution_button = QPushButton("Lösung zeigen")
        self.help_layout.addWidget(self.hint_button)
        self.help_layout.addWidget(self.solution_button)
        right_layout.addLayout(self.help_layout)
        self.lesson_splitter = QSplitter()
        self.lesson_splitter.addWidget(self.material)
        self.lesson_splitter.addWidget(self.editor_panel)
        self.lesson_splitter.setStretchFactor(1, 2)
        self.lesson_splitter.setChildrenCollapsible(False)
        self.lesson_tabs = QTabWidget()
        self.lesson_tabs.setMinimumSize(0, 0)
        study_layout.addWidget(self.lesson_splitter, 1)
        study_layout.addWidget(self.lesson_tabs, 1)
        self.study_scroll = QScrollArea()
        self.study_scroll.setWidgetResizable(True)
        self.study_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.study_scroll.setWidget(self.study)
        self.study_scroll.viewport().installEventFilter(self)
        self.stack.addWidget(self.study_scroll)
        self.progress_page = QTextBrowser()
        self.progress_page.setOpenExternalLinks(False)
        self.stack.addWidget(self.progress_page)
        self.settings_page = QWidget()
        settings_layout = QVBoxLayout(self.settings_page)
        self.theme_selector = QComboBox()
        for label, mode in (("System", "system"), ("Hell", "light"), ("Dunkel", "dark")):
            self.theme_selector.addItem(label, mode)
        self.theme_selector.setCurrentIndex(max(0, self.theme_selector.findData(progress.setting("theme", "system"))))
        settings_layout.addWidget(QLabel("Design"))
        settings_layout.addWidget(self.theme_selector)
        self.font_size = QSpinBox()
        self.font_size.setRange(12, 30)
        self.font_size.setValue(int(progress.setting("font-size", "15")))
        settings_layout.addWidget(QLabel("Textgröße"))
        settings_layout.addWidget(self.font_size)
        self.code_size = QSpinBox()
        self.code_size.setRange(12, 30)
        self.code_size.setValue(int(progress.setting("code-size", "15")))
        settings_layout.addWidget(QLabel("Codegröße"))
        settings_layout.addWidget(self.code_size)
        self.runtime_info = QLabel()
        self.runtime_info.setWordWrap(True)
        self.runtime_info.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        settings_layout.addWidget(QLabel("Sprachlaufzeit"))
        settings_layout.addWidget(self.runtime_info)
        for label in self.settings_page.findChildren(QLabel):
            label.setWordWrap(True)
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        settings_layout.addStretch()
        self.settings_scroll = QScrollArea()
        self.settings_scroll.setWidgetResizable(True)
        self.settings_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.settings_scroll.setWidget(self.settings_page)
        self.stack.addWidget(self.settings_scroll)
        self.global_stop = QPushButton("Ausführung stoppen")
        self.global_stop.setEnabled(False)
        self.global_stop.clicked.connect(self.studio.stop_button.click)
        layout.addWidget(self.global_stop)
        self.begin_button.clicked.connect(lambda: self.start_mode("beginner"))
        self.assessment_button.clicked.connect(lambda: self.start_mode("assessment"))
        self.resume_button.clicked.connect(self.resume)
        self.modules.currentIndexChanged.connect(self.load_module)
        self.roles.currentIndexChanged.connect(self.load_tasks)
        self.tasks.currentIndexChanged.connect(self.show_task)
        self.recommend_button.clicked.connect(self.recommend)
        self.skip_button.clicked.connect(self.skip)
        self.hint_button.clicked.connect(self.hint)
        self.solution_button.clicked.connect(self.solution)
        self.example_button.clicked.connect(self.example)
        self.selector_toggle.toggled.connect(self.selector_panel.setVisible)
        self.course_selector.currentIndexChanged.connect(self.switch_course)
        self.theme_selector.currentIndexChanged.connect(self.apply_theme)
        self.font_size.valueChanged.connect(self.apply_theme)
        self.code_size.valueChanged.connect(self.apply_theme)
        self.check_shortcut = QShortcut(QKeySequence("Ctrl+Return"), self)
        self.check_shortcut.activated.connect(self.studio.run_button.click)
        self.stop_shortcut = QShortcut(QKeySequence("Shift+F5"), self)
        self.stop_shortcut.activated.connect(self.studio.stop_button.click)
        self.apply_theme()
        self.refresh_dashboard()
        self.open_page("dashboard")
        self.adapt_layout()

    def open_page(self, page, *args):
        if page == "study" and self.modules.count() == 0:
            self.resume()
            return
        indexes = {"dashboard": 0, "study": 1, "progress": 2, "settings": 3}
        self.stack.setCurrentIndex(indexes[page])
        for name, button in self.nav_buttons.items():
            button.setProperty("selected", name == page)
            button.style().unpolish(button)
            button.style().polish(button)
        if page in {"dashboard", "progress"}:
            self.refresh_dashboard()

    def resume(self):
        mode = self.progress.setting("learning-mode:" + self.course.id, "beginner")
        if self.modules.count() == 0:
            self.start_mode(mode)
        self.open_page("study")
        self.recommend()

    def switch_course(self, index):
        if self.studio.running:
            return
        manifest = self.catalog[index]
        self.course = load_curriculum(manifest=manifest)
        self.progress.set_setting("selected-course", self.course.id)
        self.modules.blockSignals(True)
        self.modules.clear()
        self.modules.blockSignals(False)
        self.active_attempt = None
        self.start_mode(self.progress.setting("learning-mode:" + self.course.id, "beginner"))
        self.open_page("dashboard")

    def refresh_dashboard(self):
        states = self.progress.states(self.course)
        mastered = sum(states.get(module["id"]) == "MASTERED" for module in self.course.modules)
        placed = sum(states.get(module["id"]) == "PLACED" for module in self.course.modules)
        review = sum(states.get(module["id"]) == "REVIEW" for module in self.course.modules)
        self.progress_bar.setRange(0, len(self.course.modules))
        self.progress_bar.setValue(mastered)
        self.progress_bar.setFormat(f"Lernprüfungen {mastered} / {len(self.course.modules)}")
        self.progress_summary.setText(f"{placed} vorläufig bestätigt · {review} zur Wiederholung empfohlen")
        started = self.progress.setting("learning-mode:" + self.course.id) is not None
        self.resume_button.setVisible(started)
        if len(self._cards) != len(self.course.modules) or getattr(self, "_card_course", None) != self.course.id:
            for card in self._cards:
                self.card_grid.removeWidget(card)
                card.deleteLater()
            self._cards = []
            for index, module in enumerate(self.course.modules):
                card = QFrame()
                card.setObjectName("courseCard")
                box = QVBoxLayout(card)
                title = QLabel(module["title"])
                title.setObjectName("cardTitle")
                title.setWordWrap(True)
                title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
                box.addWidget(title)
                objective = QLabel(module["objectives"][0])
                objective.setWordWrap(True)
                objective.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
                box.addWidget(objective)
                card.state_label = QLabel()
                card.state_label.setWordWrap(True)
                box.addWidget(card.state_label)
                button = QPushButton("Lernen")
                button.clicked.connect(partial(self.open_module, index))
                box.addWidget(button)
                self._cards.append(card)
            self._card_course = self.course.id
        rows = []
        for card, module in zip(self._cards, self.course.modules):
            state = STATE_LABELS[states.get(module["id"], "NEW")]
            card.state_label.setText(state)
            rows.append(f"<tr><td>{escape(module['title'])}</td><td>{escape(state)}</td></tr>")
        self.progress_page.setHtml("<h2>Dein Lernstand</h2><table cellpadding='8'>" + "".join(rows) + "</table>")
        module = self.registry.get(self.course.language)
        capability = module.capability(current_platform())
        self.runtime_info.setText(f"{module.name} · Modul-API {module.api_version} · Modulversion {module.module_version}\n" +
                                  (getattr(module, "runtime_id", "Gebündelte Sprachlaufzeit") if capability.available else capability.reason))
        self.place_cards()

    def open_module(self, index, *args):
        if self.modules.count() == 0:
            self.start_mode("beginner")
        self.roles.blockSignals(True)
        self.roles.setCurrentIndex(self.roles.findData("practice"))
        self.roles.blockSignals(False)
        self.modules.blockSignals(True)
        self.modules.setCurrentIndex(index)
        self.modules.blockSignals(False)
        self.load_module()
        self.open_page("study")

    def place_cards(self):
        columns = max(1, min(3, max(1, self.dashboard_scroll.viewport().width() - 32) // 310))
        for index, card in enumerate(self._cards):
            self.card_grid.removeWidget(card)
            self.card_grid.addWidget(card, index // columns, index % columns)
        for index in range(3):
            self.card_grid.setColumnStretch(index, 1 if index < columns else 0)

    def apply_theme(self, *args):
        mode = self.theme_selector.currentData()
        self.progress.set_setting("theme", mode)
        self.progress.set_setting("font-size", str(self.font_size.value()))
        self.progress.set_setting("code-size", str(self.code_size.value()))
        if mode == "system":
            mode = "dark" if QApplication.instance().styleHints().colorScheme() == Qt.ColorScheme.Dark else "light"
        token = self.tokens[mode]
        self.setStyleSheet(f"""
            QWidget {{ background: {token['bg']}; color: {token['text']}; font-size: {self.font_size.value()}px; }}
            QLabel {{ background: transparent; }}
            QLabel#brandName {{ font-size: 24px; font-weight: 700; }}
            QLabel#pageTitle {{ font-size: 26px; font-weight: 700; }}
            QLabel#cardTitle {{ font-size: 18px; font-weight: 600; }}
            QLabel#secondaryText {{ color: {token['muted']}; }}
            QFrame#courseCard {{ background: {token['surface']}; border: 1px solid {token['line']}; border-radius: 12px; }}
            QFrame#courseCard QLabel {{ background: transparent; border: 0; }}
            QComboBox, QSpinBox, QPushButton {{ background: {token['surface']}; border: 1px solid {token['control']}; border-radius: 9px; min-height: 36px; }}
            QComboBox, QSpinBox {{ padding: 4px 10px; }}
            QPushButton QLabel {{ background: transparent; }}
            QPushButton:focus, QComboBox:focus, QSpinBox:focus {{ border: 2px solid {token['focus']}; }}
            QPushButton:hover {{ background: {token['sub']}; }}
            QPushButton#primaryAction {{ background: {token['blue']}; }}
            QPushButton#primaryAction QLabel {{ color: {token['blueText']}; }}
            QPushButton[selected="true"] {{ background: {token['sub']}; border-color: {token['focus']}; }}
            QPushButton:disabled QLabel {{ color: {token['muted']}; }}
            QPlainTextEdit, QTextBrowser {{ background: {token['surface']}; border: 1px solid {token['control']}; border-radius: 8px; padding: 8px; }}
            QPlainTextEdit#codeEditor {{ background: #111C28; color: #EDF4FC; font-family: monospace; font-size: {self.code_size.value()}px; }}
            QTabWidget::pane {{ border: 1px solid {token['line']}; }}
            QTabBar::tab {{ min-height: 28px; background: {token['surface']}; padding: 10px; }}
            QTabBar::tab:selected {{ border-bottom: 3px solid {token['focus']}; }}
            QProgressBar {{ border: 1px solid {token['control']}; border-radius: 8px; min-height: 28px; text-align: center; }}
            QProgressBar::chunk {{ background: {token['successbg']}; border-radius: 8px; }}
            QScrollArea {{ border: 0; }}
        """)
        self.studio.editor.set_code_size(self.code_size.value())
        self.place_cards()
        if self._compact is not None:
            self.adapt_layout()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "lesson_tabs"):
            self.adapt_layout()
            self.place_cards()

    def eventFilter(self, watched, event):
        if watched is self.dashboard_scroll.viewport() and event.type() == QEvent.Type.Resize:
            QTimer.singleShot(0, self.place_cards)
        if hasattr(self, "study_scroll") and watched is self.study_scroll.viewport() and event.type() == QEvent.Type.Resize:
            self.fit_study_height()
        return super().eventFilter(watched, event)

    def fit_study_height(self):
        height = self.study_scroll.viewport().height()
        fits = self.width() >= 1050 and height >= self.study.minimumSizeHint().height()
        self.study.setMaximumHeight(height if fits else 16777215)

    def adapt_layout(self):
        compact = self.width() < 1050
        narrow = self.width() < 760
        self.course_title.setVisible(narrow)
        self.fit_study_height()
        if compact != self._compact:
            if compact:
                self.lesson_tabs.addTab(self.material, "Aufgabe")
                self.lesson_tabs.addTab(self.editor_panel, "Code")
                self.lesson_tabs.addTab(self.studio.log, "Ergebnis")
                self.lesson_tabs.setCurrentIndex(1)
            else:
                while self.lesson_tabs.count():
                    self.lesson_tabs.removeTab(0)
                self.lesson_splitter.addWidget(self.material)
                self.lesson_splitter.addWidget(self.editor_panel)
                self.studio.layout().addWidget(self.studio.log)
                self.editor_panel.show()
                self.studio.log.show()
                available = max(600, self.width() - 230)
                self.lesson_splitter.setSizes([available // 3, available * 2 // 3])
            self._compact = compact
        self.lesson_splitter.setVisible(not compact)
        self.lesson_tabs.setVisible(compact)
        self.selector_toggle.setVisible(compact)
        self.selector_panel.setVisible(not compact or self.selector_toggle.isChecked())
        self.studio.stop_button.setVisible(not compact)
        self.global_stop.setVisible(compact and self.studio.running)
        self.header_layout.setDirection(QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight)
        self.selection_layout.setDirection(QBoxLayout.Direction.TopToBottom if compact else QBoxLayout.Direction.LeftToRight)
        self.action_layout.setDirection(QBoxLayout.Direction.TopToBottom if compact else QBoxLayout.Direction.LeftToRight)
        self.start_choice_layout.setDirection(QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight)
        self.body.setDirection(QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight)
        self.body.removeWidget(self.navigation)
        self.body.insertWidget(1 if narrow else 0, self.navigation)
        short = {"dashboard": "Start", "study": "Kurs", "progress": "Stand", "settings": "Mehr"}
        full = {"dashboard": "Übersicht", "study": "Kurs", "progress": "Fortschritt", "settings": "Einstellungen"}
        columns = 2 if narrow and self.font_size.value() > 20 else 4
        for index, (page, button) in enumerate(self.nav_buttons.items()):
            self.nav_layout.removeWidget(button)
            self.nav_layout.addWidget(button, index // columns if narrow else index, index % columns if narrow else 0)
            button.setText(short[page] if narrow else full[page])
            button.setToolTip(full[page])
        nav_width = max(140, max(button.label.fontMetrics().horizontalAdvance(full[page]) + 32
                                 for page, button in self.nav_buttons.items()))
        self.navigation.setMinimumWidth(0)
        self.navigation.setMaximumWidth(16777215 if narrow else nav_width)
        for index in range(5):
            self.nav_layout.setRowStretch(index, 1 if not narrow and index == 4 else 0)
        if compact and self.modules.count():
            self.lesson_tabs.setTabVisible(0, self.studio.exercise.role == "practice")
        self.hint_button.setVisible(self.studio.exercise.role != "placement")
        self.solution_button.setVisible(self.studio.exercise.role != "placement")
        for control in self.findChildren(QPushButton) + self.findChildren(QComboBox) + self.findChildren(QSpinBox):
            control.setMinimumHeight(48 if narrow else 36)
        if not compact:
            self.material.setVisible(self.studio.exercise.role == "practice")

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
        self.open_page("study")
        self.load_module()
        self.refresh_dashboard()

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
        if role == "practice":
            next_index = next((index for index in range(self.tasks.count())
                               if not self.progress.passed(self.tasks.itemData(index)["id"], self.course.version)), 0)
            self.tasks.setCurrentIndex(next_index)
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
        if self._compact:
            self.lesson_tabs.setTabVisible(0, exercise.role == "practice")
        else:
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
        self.adapt_layout()

    def set_busy(self, busy):
        for widget in (self.modules, self.roles, self.tasks, self.recommend_button,
                       self.skip_button, self.example_button, self.example_selector, self.answers, self.course_selector):
            widget.setEnabled(not busy)
        self.global_stop.setEnabled(busy)
        self.global_stop.setVisible(bool(self._compact and busy))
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
        if getattr(self, "_closing", False):
            QTimer.singleShot(0, self.close)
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
        self.refresh_dashboard()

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
        if self.studio.running:
            self._closing = True
            event.ignore()
            self.studio.abort("CANCELLED", "Fenster geschlossen")
            return
        self.studio.close()
        super().closeEvent(event)
