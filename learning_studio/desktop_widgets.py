"""Qt-Editor nutzt ausschließlich die Syntaxdaten des gewählten Sprachmoduls."""
import json
from pathlib import Path
from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPainter, QSyntaxHighlighter, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QLabel, QPlainTextEdit, QPushButton, QSizePolicy, QVBoxLayout, QWidget


class ModuleHighlighter(QSyntaxHighlighter):
    def __init__(self, document):
        super().__init__(document)
        self.syntax = None
        tokens = json.loads((Path(__file__).resolve().parents[1] / "assets/design-tokens.json").read_text(encoding="utf-8"))
        self.colors = {"keyword": tokens["editor"]["syntaxBlue"], "number": tokens["dark"]["warning"],
                       "string": tokens["editor"]["syntaxGreen"], "comment": tokens["editor"]["lineNumber"]}


    def highlightBlock(self, text):
        if self.syntax is None:
            return
        spans, state = self.syntax.spans(text, self.previousBlockState())
        self.setCurrentBlockState(state)
        for start, count, role in spans:
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(self.colors.get(role, "#EDF4FC")))
            # Qt positions use UTF-16 code units, adapter positions use Unicode.
            offset = len(text[:start].encode("utf-16-le")) // 2
            length = len(text[start:start + count].encode("utf-16-le")) // 2
            self.setFormat(offset, length, fmt)


class LineNumbers(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self):
        return QSize(self.editor.gutter_width(), 0)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setFont(self.editor.font())
        painter.fillRect(event.rect(), QColor("#142231"))
        painter.setPen(QColor("#8FA9C3"))
        block = self.editor.firstVisibleBlock()
        top = round(self.editor.blockBoundingGeometry(block).translated(self.editor.contentOffset()).top())
        height = self.editor.fontMetrics().height()
        while block.isValid() and top <= event.rect().bottom():
            block_height = round(self.editor.blockBoundingRect(block).height())
            if block.isVisible() and top + block_height >= event.rect().top():
                painter.drawText(0, top, self.width() - 8, height,
                                 Qt.AlignmentFlag.AlignRight, str(block.blockNumber() + 1))
            top += block_height
            block = block.next()


class CodeEditor(QPlainTextEdit):
    def __init__(self):
        super().__init__()
        self.setObjectName("codeEditor")
        self.setAccessibleName("Code-Editor")
        self.indent_width = 4
        self.setMinimumSize(0, 0)
        self.highlighter = ModuleHighlighter(self.document())
        self.gutter = LineNumbers(self)
        self.blockCountChanged.connect(self.update_gutter)
        self.updateRequest.connect(self.scroll_gutter)
        self.set_code_size(15)
        self.update_gutter()

    def set_module(self, module):
        self.indent_width = module.editor.indent_width
        self.highlighter.syntax = module.editor.syntax
        self.highlighter.rehighlight()
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * self.indent_width)

    def set_code_size(self, size):
        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        font.setPixelSize(size)
        self.setFont(font)
        self.update_gutter()

    def gutter_width(self):
        return 16 + self.fontMetrics().horizontalAdvance("9") * len(str(max(1, self.blockCount())))

    def update_gutter(self, *args):
        self.setViewportMargins(self.gutter_width(), 0, 0, 0)
        self.gutter.update()

    def scroll_gutter(self, rectangle, dy):
        if dy:
            self.gutter.scroll(0, dy)
        else:
            self.gutter.update(0, rectangle.y(), self.gutter.width(), rectangle.height())
        if rectangle.contains(self.viewport().rect()):
            self.update_gutter()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        bounds = self.contentsRect()
        self.gutter.setGeometry(QRect(bounds.left(), bounds.top(), self.gutter_width(), bounds.height()))

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Tab and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.focusNextPrevChild(True)
            return
        if event.key() == Qt.Key.Key_Tab and event.modifiers() == Qt.KeyboardModifier.NoModifier:
            self.insertPlainText(" " * self.indent_width)
            return
        if event.key() == Qt.Key.Key_Backtab:
            cursor = self.textCursor()
            position = cursor.position()
            cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock)
            leading = len(cursor.block().text()) - len(cursor.block().text().lstrip(" "))
            remove = min(self.indent_width, leading)
            for _ in range(remove):
                cursor.deleteChar()
            cursor.setPosition(max(cursor.block().position(), position - remove))
            self.setTextCursor(cursor)
            return
        super().keyPressEvent(event)

class TextButton(QPushButton):
    """Native button with wrapping text for large fonts and narrow windows."""
    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self.label = QLabel(text, self)
        self.label.setTextFormat(Qt.TextFormat.PlainText)
        self.label.setWordWrap(True)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        box = QVBoxLayout(self)
        box.setSizeConstraint(QVBoxLayout.SizeConstraint.SetNoConstraint)
        self.label.setMinimumWidth(0)
        self.label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        box.setContentsMargins(10, 7, 10, 7)
        box.addWidget(self.label)
        self.setAccessibleName(text)
        self.setMinimumWidth(0)

    def setText(self, text):
        self.label.setText(text)
        self.setAccessibleName(text)
        self.updateGeometry()

    def text(self):
        return self.label.text()

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return max(36, self.label.heightForWidth(max(1, width - 20)) + 14)

    def minimumSizeHint(self):
        return QSize(0, 36)

    def sizeHint(self):
        width = max(140, max((self.label.fontMetrics().horizontalAdvance(word)
                              for word in self.text().split()), default=0) + 20)
        return QSize(width, self.heightForWidth(width))
