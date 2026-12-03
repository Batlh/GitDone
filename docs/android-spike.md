
# Android-Spike

Der Workflow Android PySide6 feasibility baut einen separaten technischen Qt-Widgets-Spike auf Ubuntu 24.04.
Der Spike enthält ein festes Offline-Beispiel und verwendet einen eigenen Test-Paketnamen.
Das Produktpaket bleibt io.github.batlh.GitDone.

Der Workflow führt keinen Release aus. Er lädt die Debug-APK, SHA256SUMS.txt und ausgewählte Prüfberichte als GitHub-Actions-Artefakt hoch.
Die Artefakte erscheinen erst nach bestandenen Prüfungen für Manifest, ARM64-ABI, ZIP-Integrität, 16-KiB-Ausrichtung, Debug-Signatur und enthaltenen Anwendungscode.
Android-Berechtigungen sind für diesen Spike vollständig ausgeschlossen.

PySide6 und Shiboken6 werden gemeinsam auf 6.12.1 gepinnt. Der Android-Host verwendet CPython 3.12.16.
Die aktuelle python-for-android-Recipe erzeugt CPython 3.14.2. Ein aktueller Ziel-Python-Patch und ein eigener abbrechbarer Worker sind vor einer Produktfreigabe zu qualifizieren.
Die APK ist als Debug-Spike gekennzeichnet. Die Desktop-Tests prüfen CPython 3.14.10 unter Windows und Linux sowie 3.12.16 unter Linux.

Cloud-Buildbefunde ersetzen weder den GitHub-Actions-Lauf noch die Installation auf einem Android-Gerät.
Ein Gerätetest muss Start, UTF-8-Ausgabe und Offline-Verhalten im Flugmodus bestätigen.
Der vollständige Lernbetrieb und die freie Android-Codeausführung sind noch in Entwicklung.
