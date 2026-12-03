"""Qt-Android-UI-Spike mit eingebautem Offline-Beispiel, ohne freien Code-Runner."""
import sys
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel, QPushButton

def create_window():
    window = QWidget()
    window.setWindowTitle('GitDone · Android-Spike')
    layout = QVBoxLayout(window)
    layout.addWidget(QLabel('Python offline · Bedingungen'))
    output = QLabel('Beispiel mit 16, 20 und 25 A ausführen')
    output.setWordWrap(True)
    layout.addWidget(output)
    button = QPushButton('Beispiel ausführen')
    def example():
        rows = []
        for value in (16, 20, 25):
            state = 'Normalbetrieb' if value <= 16 else 'Überlast' if value <= 20 else 'Abschaltung'
            rows.append(f'{value} A: {state}')
        output.setText('\n'.join(rows))
    button.clicked.connect(example)
    layout.addWidget(button)
    return window, button, output

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window, _, _ = create_window()
    window.show()
    sys.exit(app.exec())
