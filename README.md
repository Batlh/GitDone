# GitDone · Learning Studio

![GitDone](assets/icon/gitdone-128.png)

GitDone ist eine Offline-Lernsoftware für Programmierung. Python ist die erste unterstützte Sprache. Weitere Sprachen können durch eigene Sprachmodule, Kursinhalte und Laufzeiten ergänzt werden.

## Aktueller Stand

Der Desktop enthält einen allgemeinen Python-Anfängerkurs mit zwölf Modulen, 24 Beispielen, 60 Codeaufgaben und 24 Verständnisfragen. Du kannst von Null beginnen oder deine Vorkenntnisse mit Fragen und praktischen Aufgaben prüfen. Hinweise und Musterlösungen erscheinen auf Wunsch. Entwürfe werden beim Schreiben gespeichert, bestandene Aufgaben bleiben nach einem Neustart erhalten.

Die Oberfläche bietet Hell-/Dunkelmodus, skalierbare Schrift, Syntaxfarben, Zeilennummern und eine kompakte Ansicht für schmale Fenster.

Die CI erzeugt portable Windows- und Linux-Testausgaben sowie getrennte Android-QA-Builds. Die Android-Slim-Ausgabe wurde auf einem Note 20 unter Android 13 geprüft; sie bleibt eine Testversion.

## Starten

Geprüft sind Python 3.14 und Python 3.12 unter den in GitHub Actions aufgeführten Plattformen. Installiere die Desktop-Abhängigkeiten und starte die Anwendung aus dem Projektordner.

```sh
python -m pip install -r requirements.txt
python studio.py
```

Der Lernbetrieb funktioniert offline. Für die erstmalige Installation der Abhängigkeiten wird eine Internetverbindung benötigt.

Führe ausschließlich eigenen, vertrauenswürdigen Übungscode aus. Der Worker besitzt die Datei- und Netzwerkrechte deines Benutzerkontos. Zeitlimit und Stoppen betreffen derzeit den direkten Worker-Prozess.

## Portable Windows-Testausgabe

Im erfolgreichen [Tests-Workflow](https://github.com/Batlh/GitDone/actions/workflows/checks.yml) enthält das Artefakt GitDone-Windows-x64-portable das Anwendungspaket und SHA256SUMS.txt.
Entpacke gitdone-windows-x64-portable.zip vollständig und starte gitdone/gitdone.exe. Python und Kurse sind enthalten.
Der Ordner _internal gehört zur Anwendung. Die Testausgabe hat keine Windows-Codesignatur.
Build und Prüfung sind in [docs/windows-build.md](docs/windows-build.md) beschrieben.

## Portable Linux-Testausgabe

Das Artefakt GitDone-Linux-x86_64-portable im Tests-Workflow enthält das Anwendungspaket und SHA256SUMS.txt. Entpacke gitdone-linux-x86_64-portable.tar.gz vollständig und starte gitdone/gitdone. Python und Kurse sind enthalten.
Die erste Paketplattform ist Ubuntu 24.04 x86_64 mit glibc 2.39; andere Distributionen benötigen eine eigene Prüfung. Build- und Offline-Prüfung beschreibt [docs/linux-build.md](docs/linux-build.md).

## Entwicklung

Der Lernkern unter learning_studio trennt Sprachmodule, Kursdaten, Bewertung und Lernstand vom Desktop-Frontend. Das Kursformat und die Erweiterungspunkte sind in [docs/architecture.md](docs/architecture.md) beschrieben.

Die Prüfungen lassen sich mit python check_core.py, python check_desktop.py, python check_learning.py und python check_modules.py ausführen. Die Kursprüfung führt alle Referenzlösungen über den Desktop-Runner aus. Ein zusätzliches Testmodul prüft die sprachneutralen Schnittstellen.

## Lizenz

Der eigene Quellcode steht unter [Apache-2.0](LICENSE). Hinweise zu verwendeten Bibliotheken stehen in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
