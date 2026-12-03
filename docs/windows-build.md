# Portable Windows-Ausgabe

Der Tests-Workflow baut auf Windows 2025 x64 mit CPython 3.14.10 und den gepinnten Abhängigkeiten aus requirements.txt und packaging/windows/requirements-build.txt.
PyInstaller erstellt ein Ordnerpaket. QtCore, QtGui und QtWidgets stammen aus PySide6-Essentials 6.12.1 und Shiboken6 6.12.1.
Die getrennte CPython-Laufzeit für Lernprogramme stammt aus dem offiziellen eingebetteten Windows-x64-Paket 3.14.10.
Der Build prüft vor dem Entpacken dessen SHA-256 gegen 90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159.

```powershell
python -m pip install -r requirements.txt -r packaging/windows/requirements-build.txt
python packaging/windows/build.py --output "$env:RUNNER_TEMP/gitdone-portable"
```

Das Paket enthält die Anwendung, Kurse, Icons, Design-Daten, Interpreter, Lizenztexte und build-info.json mit Quellcommit, Bibliotheksversionen und Interpreter-Hash.
Die Qt-Lizenztexte unter packaging/qt stammen aus dem passenden offiziellen Quellstand und ergänzen die Wheel-Lizenzdateien. Ihre SHA-256 werden vor dem Kopieren geprüft.
Ein frisches temporäres Profil hält den Buildtest getrennt vom persönlichen Lernstand.
Die CI entpackt das ZIP an einen neuen Pfad und startet gitdone.exe --self-test mit leerem PATH und ohne Entwicklungsumgebung.
Der Test öffnet die normale Lernoberfläche, beginnt den Anfängerkurs und bewertet dessen erste Referenzlösung über den gebündelten Worker.
Ein Fehler oder Timeout verhindert den Artefakt-Upload. SHA256SUMS.txt beschreibt das endgültige ZIP.

Zum Benutzen das vollständige ZIP entpacken und gitdone/gitdone.exe starten. Der Ordner _internal muss bei der Anwendung bleiben.
Fortschritt liegt im persönlichen Windows-Anwendungsdatenordner. Die Lernsoftware funktioniert nach dem Entpacken offline.
Dieses CI-Artefakt ist eine Testausgabe ohne Windows-Codesignatur. Tagging und Release-Veröffentlichung sind gesonderte Schritte.
Die UI verwendet dynamische Qt-Bibliotheken im mitgelieferten Ordner; die Bibliotheken und ihre Lizenztexte bleiben zugänglich.
