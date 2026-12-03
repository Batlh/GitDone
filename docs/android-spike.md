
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

## Qualifikation von CPython 3.14.10

Ein zusätzlicher Matrixjob prüft CPython 3.14.10 parallel zur bisherigen 3.14.2-Basis.
Beide Python-Recipes erhalten dieselbe Version und denselben offiziellen Quellarchiv-Hash.
Nur im 3.14.10-Job wird auf dem exakt gepinnten p4a-Stand der versionierte Patch p4a-31410-candidate.patch angewandt.
Er überspringt ausschließlich für 3.14.10 eine bereits enthaltene ARM-Zuordnungskorrektur.
Alle anderen Upstream-Patches bleiben aktiv. Basis-Commit und Overlay-Hash werden im Build geprüft.
Das Artefakt enthält einen Bericht zum statischen Versionsmarker der eingebetteten Bibliothek.
Der tatsächliche Android-Start und die Runtime-Version auf einem Gerät bleiben gesondert zu prüfen.

Der Worker unter android-worker ist ein separater Kandidat. Seine Host-Tests sind Teil der Desktop-CI.
Die gemeinsame Lernoberfläche verwendet ihn über einen expliziten ServiceRequest-Kandidaten. Der bestehende Qt-Spike bleibt separat. Der neue native Controller und das vollständige App-Paket benötigen eigenständige Cloud-/Gerätequalifikation; siehe [android-app-integration.md](android-app-integration.md).

## Icon

Der Build übernimmt das freigegebene GitDone-Icon aus assets/icon.
Die zusätzlichen Android-Ressourcen unter packaging/android/icons liefern adaptive Ebenen und die monochrome Variante ab API 33.
Der Build prüft die enthaltenen adaptiven XML-Ressourcen im APK.
Launcher-Darstellung und Masken müssen zusätzlich auf einem Android-Gerät geprüft werden.

Der getrennte Workflow Android integrated QA baut den echten Einstieg mit Core-Abh�ngigkeiten und nativem Worker. Die bisherigen Spike-Jobs behalten ihren eigenen Paketnamen und Pr�fumfang. Details stehen in [android-app-integration.md](android-app-integration.md).
