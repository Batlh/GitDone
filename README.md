# GitDone · Learning Studio

## Checkpoint 0.1.0 · 2. Dezember 2026

Erster Windows-Prototyp gemäß Projektkonzept v0.1. Starte die Offline-Aufgabe über `studio.py`. Getestet mit CPython 3.12.14 und PySide6 6.12.0. In einer Python-3.12-Umgebung genügt einmalig `python -m pip install -r requirements.txt`, danach `python studio.py`. Der Lernbetrieb selbst benötigt keine Verbindung.

Die Strommesswert-Aufgabe bewertet sieben Eingaben in separaten Prozessen. Entwürfe und abgeschlossene Aufgaben liegen in der lokalen SQLite-Datenbank unter %LOCALAPPDATA%/GitDone. Der automatisierte Oberflächentest läuft mit `python check_desktop.py` und verwendet eine temporäre Datenbank.

Der Worker ist nur für eigenen, vertrauenswürdigen Code vorgesehen. Zeitlimit und Stoppen betreffen den direkten Worker. Prozessbaum-Isolation, Dateisystem-, Netzwerk- und Speicherbeschränkungen sowie eine mitgelieferte Runtime sind offen.

## Arbeitsverzeichnis und Android-Paket

Arbeitsverzeichnis: D:\GitDone
Android applicationId / Paketname: io.github.batlh.GitDone

## Android und Releases

Vorlage ist Batlh/Kasse. Vorgesehene Dateinamen sind gitdone.apk für latest und gitdone-<Version>.apk für versionierte Releases. Der Keystore verwendet den Alias gitdone. Die lokalen Geheimnisse für spätere Build-Jobs heißen SIGNING_STORE_B64 und ANDROID_KEY_PASSWORD.

Nächster Checkpoint ist ein arm64-Android-Prototyp mit Offline-Interpreter, abbrechbarem Worker und Prüfung der Berechtigungen auf einem Gerät. Eine APK und ein portables Windows-Paket stehen noch aus.


## Lizenz und Modularität

Eigener Quellcode steht unter Apache-2.0, siehe LICENSE. Sprachmodule, Kursformat und Lernstand sind im GUI-unabhängigen Paket learning_studio implementiert. Python ist das erste Sprachmodul. Erweiterungspunkte stehen in docs/architecture.md.
