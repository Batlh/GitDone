# Sprachmodul-API 1

Die Schnittstellen stehen in learning_studio/languages.py. Die explizite Registrierung geprüfter Adapter erfolgt in learning_studio/bundled.py.
Ein zusätzliches Sprachmodul ergänzt seinen Adapter und seine gebündelten Kursmanifeste. UI, Speicherung, Einstufung und Routing arbeiten weiter mit denselben Verträgen.

## Identität und Versionen

Ein Sprachmodul liefert api_version=1, module_version, eine dauerhafte id und einen Anzeigenamen.
Sprach-, Kurs-, Aufgaben- und Kompetenz-IDs bleiben über Veröffentlichungen stabil.
Kurs-IDs sind im Register global eindeutig. Kompetenz-IDs beginnen mit der Sprach-ID und einem Punkt.
Der Python-Kurs referenziert 36 Kompetenz-IDs aus seinen Kursabschnitten.

CourseManifest enthält manifest_version=1, id, language, version, title, locale, path und schema_version.
Inhaltsversion und Formatversion sind getrennte Felder.
Das Register prüft API-Version, Kurs-ID-Eindeutigkeit und Eigentümer. Der Parser prüft Format, Verweise, Reihenfolge und Voraussetzungen.
Die Python-Manifestdatei liegt unter courses/python/manifest.json.

## Adapter

| Bestandteil | Vertrag |
|---|---|
| Editor | EditorSpec liefert Dateiendung, Einrückungsbreite und Syntaxadapter. |
| Syntax | spans(text, previous_state) liefert Unicode-Position, Länge, Farbrolle sowie den folgenden Blockzustand. Die Qt-Oberfläche übernimmt die Umrechnung auf UTF-16. |
| Bewertung | preflight(source, requirements) liefert READY, FAIL oder UNAVAILABLE. compare vergleicht tatsächliche und erwartete Ausgabe nach dem Aufgabenvertrag. |
| Laufzeit | prepare(source, workspace) legt Eingaben und Quellen im frischen Arbeitsordner ab und liefert Command, ExecutionPlan oder ServiceRequest. Die Methode führt selbst keine Compiler oder Lernprogramme aus. |
| Mehrstufige Laufzeit | ExecutionPlan enthält asynchrone Vorbereitungsschritte und einen abschließenden Laufbefehl. stdin wird an den Laufbefehl übergeben. Zeit- und Ausgabelimit gelten pro Testfall einschließlich Vorbereitung. |
| Plattform | capability(platform) liefert Verfügbarkeit und eine verständliche Begründung. Bekannte Plattform-IDs sind windows, linux, macos und android. |

Sprachabhängige Strukturregeln liegen als Daten in structural_requirements. Ihr kind identifiziert die Regel.
Das jeweilige Bewertungsmodul interpretiert die weiteren Parameter. Fehlende Bewertungsfähigkeiten ergeben UNAVAILABLE.
Die Python-spezifische Syntax-, AST- und Laufzeitlogik befindet sich unter learning_studio/adapters/python.py.
Der generische Core verwendet Ausgaben, IDs, Rollen und Beobachtungen.

ServiceRequest enthält eine feste gebündelte runtime_id und den Quelltext für einen Plattform-Service. Die Qt-Oberfläche führt diesen Quelltext nicht selbst aus. Derzeit ist python.p4a.service.v1 explizit registriert. Kursdateien dürfen weder Laufzeitbibliotheken noch Service-Klassen auswählen. Der Android-Adapter meldet Verfügbarkeit erst bei initialisierter nativer Brücke; vollständige Gerätequalifikation bleibt gesondert.

## Vertrauen und Offlinebetrieb

Ausführbare Adapter sind Bestandteil der geprüften Anwendung und werden durch deren Composition Root registriert.
Kursdateien enthalten Lerninhalte und Aufgaben. Zusätzliche ausführbare Plugin-Einstiegspunkte werden durch das Kursschema abgewiesen.
Runtimes müssen für die jeweilige Distribution bereitgestellt und geprüft werden. Der Lernbetrieb benötigt weder Netz noch Benutzerkonto.
Eine fehlende Laufzeit lässt Inhalte und Entwürfe nutzbar und deaktiviert die Ausführung mit einer Begründung.

## Lernstand und Profile

SQLite speichert Entwürfe über dauerhafte Aufgaben-IDs und Abschlüsse über Aufgaben-ID und Kursversion.
Einstufungsbelege behalten Kurs-ID, Inhaltsversion, Kursabschnitt, Aufgabe, Frage, Hilfen und Ergebnis.
Eine dauerhaft gespeicherte Zuordnung bindet jede Kurs-ID an ihr Sprachmodul. Das Register verhindert doppelte Kurs-IDs, und die Datenbank weist eine spätere Übernahme durch ein anderes Sprachmodul zurück.
Routing und Einstufung beziehen sich auf den gewählten Kurs. Persönliche Übungen und frühere v1-Aufgaben werden nicht als Standardfortschritt des Anfängerkurses übernommen.
Der Import persönlicher Profile und weitere Profiloberflächen sind Folgearbeiten.

## Nachweis und Plattformgrenzen

check_modules.py registriert ausschließlich für Tests ein minimales zweites Modul mit eigener Syntax, Einrückung, Bewertung und einem zweistufigen Ausführungsplan.
Es prüft Kurs-/Sprachtrennung, fehlende Runner, API-Versionen und die Abweisung ausführbarer Plugin-Angaben.
Die produktive Registrierung enthält weiterhin Python.

Der Desktop beendet bisher den direkten Worker. Betriebssystemseitige Isolation und Prozessbaum-Bereinigung bleiben offen.
Android benötigt einen separat geprüften Service-Controller. Die gemeinsame Lernoberfläche ist über ServiceRequest und learning_studio/android_controller.py mit dem Worker-Kandidaten verbunden. Die native Java-/JNI-Brücke unter android-native benötigt Cloud-Kompilierung und Gerätetests. Ihr aktueller Prüfstatus steht in android-app-integration.md.
Die Android-CI baut den separaten Qt-Spike und prüft dessen native Bibliotheken, Manifest und Debug-Artefakt.
Gerätestart, Tastatur, Screenreader und Android-Worker-Lifecycle sind gesondert zu prüfen.
