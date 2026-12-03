# Architektur

GitDone besteht aus einem sprachneutralen Lernkern, explizit registrierten Sprachmodulen und plattformspezifischen Oberflächen und Prozesssteuerungen.
Die versionierten Verträge und der Erweiterungsweg sind in [module-api.md](module-api.md) beschrieben.

## Lernkern

Kursparser, Ausgabeformate, SQLite-Lernstand, Einstufung und Routing verwenden Sprach-, Kurs-, Aufgaben- und Kompetenz-IDs.
jsonschema prüft das mitgelieferte Kursformat. Kursmanifeste ordnen geprüfte Inhalte ihrem Sprachmodul zu.
Beobachtungen werden pro Kursversion gespeichert. Die Datenbank schützt die dauerhafte Zuordnung einer Kurs-ID zu ihrem Sprachmodul.
Vorhandene v1-Entwürfe und Kursversuche werden bei den implementierten Migrationen übernommen.

## Sprachmodule

Die gebündelte Registrierung steht in learning_studio/bundled.py.
Python ist das erste produktive Modul und liefert Editor-, Syntax-, Bewertungs- und Laufzeitadapter.
Neue Sprachen können eigene Adapter und Manifeste ergänzen.
Ein Testmodul weist den gemeinsamen Ablauf einschließlich asynchroner Vorbereitungsschritte nach.

## Desktop

Die Qt-Oberfläche zeigt Kursübersicht, Aufgaben, Lernstand und Einstellungen aus den geladenen Kursdaten.
Ein gemeinsamer Runner steuert Command und ExecutionPlan mit QProcess, frischem Arbeitsordner, stdin, getrennter Ausgabe, Timeout und Ausgabelimit.
Die Oberfläche passt sich mit Splitter, Reitern, umgebrochener Navigation und scrollbaren Inhalten an die Fenstergröße an.
Design-Tokens und freigegebene Icons liegen unter assets.

## Android und Distribution

Die Android-CI prüft den separaten Qt-Spike mit ARM64-Debug-APK. Einzelheiten stehen in [android-spike.md](android-spike.md).
Der Host-/Service-Kandidat unter android-worker definiert die spätere Transport- und Lifecycle-Schnittstelle.
main.py öffnet die gemeinsame portable Lernoberfläche einschließlich Kursen, Einstufung und Fortschritt. Der Android-Service-Adapter ist als Integrationskandidat angebunden. Java-/JNI-Brücke, APK-Paketierung und Geräte-Lifecycle sind noch zu qualifizieren. Der Packaging-Vertrag steht in [android-app-integration.md](android-app-integration.md).

Ein portables Desktop-Paket benötigt eine mitgelieferte Interpreter-Laufzeit. In einem eingefrorenen Paket verweist sys.executable auf die Anwendung.
Das portable Windows-Paket liefert deshalb einen separaten offiziellen CPython-Interpreter unter _internal/runtime mit. Der Python-Adapter verwendet diesen geprüften absoluten Pfad. Fehlt die Laufzeit, deaktiviert der Adapter die Ausführung mit einer Begründung.
Die CI testet die vollständig entpackte Anwendung an einem anderen Pfad ohne Python im Suchpfad über ihren regulären Qt- und Bewertungsablauf.
Einzelheiten stehen in [windows-build.md](windows-build.md).
Worker laufen bisher mit den Rechten des Benutzerkontos. Prozessbaum-Bereinigung und Betriebssystem-Isolation sind offene Plattformaufgaben.
