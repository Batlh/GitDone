# GitDone · Learning Studio

GitDone ist eine Offline-Lernsoftware für Programmierung. Python ist die erste unterstützte Sprache. Weitere Sprachen können durch eigene Sprachmodule, Kursinhalte und Laufzeiten ergänzt werden.

## Aktueller Stand

Der Windows-Desktop-Prototyp enthält eine Python-Aufgabe zu Bedingungen. Eigener Code wird an sieben Eingaben geprüft. Entwürfe werden beim Schreiben gespeichert, bestandene Aufgaben bleiben nach einem Neustart erhalten.

Eine installierbare Android-App und eine portable Windows-Ausgabe sind in Entwicklung.

## Starten

Voraussetzung ist Python 3.12. Installiere die Desktop-Abhängigkeiten und starte die Anwendung aus dem Projektordner.

```sh
python -m pip install -r requirements.txt
python studio.py
```

Der Lernbetrieb funktioniert offline. Für die erstmalige Installation der Abhängigkeiten wird eine Internetverbindung benötigt.

Führe ausschließlich eigenen, vertrauenswürdigen Übungscode aus. Der Worker besitzt die Datei- und Netzwerkrechte deines Benutzerkontos. Zeitlimit und Stoppen betreffen derzeit den direkten Worker-Prozess.

## Entwicklung

Der Lernkern unter learning_studio trennt Sprachmodule, Kursdaten, Bewertung und Lernstand vom Desktop-Frontend. Das Kursformat und die Erweiterungspunkte sind in [docs/architecture.md](docs/architecture.md) beschrieben.

Die Prüfungen lassen sich mit python check_core.py und python check_desktop.py ausführen.

## Lizenz

Der eigene Quellcode steht unter [Apache-2.0](LICENSE). Hinweise zu verwendeten Bibliotheken stehen in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
