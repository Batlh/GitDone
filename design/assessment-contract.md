# GitDone – Offline-Auswertung und Einstufung v2 (Kandidat)

Stand: 03.12.2026. Allgemeine deutschsprachige Python-Einführung, ohne private Nutzerdaten. Diese Spezifikation ist ein Integrationsvorschlag, kein produktiv implementiertes UI-/Datenbank- oder Sicherheitskonzept. Android-Runtime/Worker bleibt eine getrennte Aufgabe. Kein Netzwerk, Konto oder KI für Kurs und Einstufung erforderlich.

## Umfang und Datenvertrag

- `courses/python/de/beginner/course.json`: 12 aufeinanderfolgende Module, je zwei Lehrabschnitte mit ausführbaren Beispielen, zwei Übungsaufgaben, ein Lerncheckpoint, eine Platzierungsaufgabe, eine Wiederholungsaufgabe und zwei voneinander verschiedene Verständnisfragen (Platzierung und Wiederholungsprüfung). Erster Einstieg ab null Vorkenntnissen, danach Python-Kernkompetenzen bis zum Mini-Projekt.
- `design/course-schema-v2.json`: JSON Schema Draft 2020-12; bewusst striktes Kandidatenformat neben dem bestehenden v1-Format. UTF-8. Keine Migration bestehender Aufgaben-IDs oder Lerndaten durch diesen Kandidaten.
- IDs sind dauerhaft, disjunkt zum v1-Bestand; keine Uminterpretation alter Ergebnisse. Module sind topologisch geordnet, Voraussetzungen bilden einen azyklischen gerichteten Graphen. Reihenfolgen sind ab 1 fortlaufend. Jedes Modul hat zwei freie Übungsaufgaben und genau je eine Aufgabe pro weiterer Rolle. `placement_question` und `retest_question` haben unterschiedliche IDs und Fragen; correct ist nullbasierter Index in choices. Validator prüft auch Grenzen der Antwortindizes und Querverweise.
- `reference_solution` dient ausschließlich einer ausdrücklich angeforderten Lösung und der Validierung des Inhalts. Referenzlösungen sind nicht die einzige zulässige Lösung. Keine Ausführung fremder Referenzlösungen durch die App; nur geprüfte, kuratierte Kursversionen importieren. Testdaten sind öffentlich auf dem Gerät und nicht geheim.
- `structural_requirements` sind didaktische, syntaktische Zusatzbedingungen, keine Sicherheitskontrolle. Nur dort, wo die Aufgabenstellung eine konkrete Konstruktion verlangt (z. B. Funktionen), kann eine passende Ausgabe allein zu wenig sein. Parser prüft AST in lesendem Modus; Alternativen mit derselben semantischen Aussage akzeptieren, soweit der deklarierte Vertrag sie unterstützt. Der Kandidat prüft direkte Zuweisung, Funktionsdefinition mit Rückgabe, sichtbar vorkommende Funktions-/Modulaufrufe und Binäroperatoren. Strukturelle Treffer beweisen keinen tatsächlich wirksamen Kontrollfluss. Im Zweifel Ergebnis UNSICHER statt falsches Kompetenzurteil.
- Lehrabschnitte in Modulreihenfolge, einfache Sprache und zunehmend mehr Eingaben/Tests. Texte und Beispiele sind neutral; persönliche Lernspuren oder SPS-Profile bleiben getrennte optionale lokale Profile, nicht Bestandteil des öffentlichen Kurses.
- Produktionsintegration: Kursdatei vor Aktivierung semantisch prüfen, Quelle und Versions-ID speichern; fehlerhafte/neue unverstandene Version nicht stillschweigend laden. Unterstützte Runtime-Fähigkeit pro Gerät separat prüfen.

## Auswertung von Code

Jeder Test startet einen neuen abbrechbaren Worker mit vorgegebenem stdin, utf-8, Zeit- und Ausgabelimit. Keine Ausführung im UI-Prozess. Ein Worker in einem getrennten Prozess allein ist keine Sicherheits-Sandbox; keine Behauptung eines nachgewiesenen Schutzes. Übungsbetrieb nur für vertrauten, selbst geschriebenen Code; externe Codekopien niemals automatisch ausführen. Keine persönlichen Dateien oder Netzwerk für diesen Kurs nötig; für spätere Dateiaufgaben nur ausdrücklich freigegebene temporäre Übungsdaten. Der Kurs verlangt keine Dateizugriffe. Android: Worker/Timeout muss separat praktisch verifiziert werden, andernfalls Codebewertung auf dieser Plattform UNAVAILABLE; GUI bleibt bedienbar.

1. Text/Struktur: Syntaxprüfung; SyntaxError = FAIL (mit verständlicher Meldung); deklarierte Strukturbedingungen prüfen, sofern Grading-Backend unterstützt. Fehlt diese Fähigkeit, Ergebnis UNAVAILABLE, nicht falsch. Strukturanforderungen sind kein Ersatz für Verhaltenstests.
2. Tests: stdin exakt wie gespeichert einschließlich Zeilenende; jede Ausführung speist alle Eingabezeilen, schließt stdin danach. Exitstatus 0 erwartet. stdout UTF-8 dekodieren; CRLF/CR zu LF normalisieren, sonst keine Änderungen (keine Trimmung, keine Ignorierung von Zusatzzeilen, Leerzeichen, Groß-/Kleinschreibung). Leere Ausgabe ist leerer String; abschließender Zeilenwechsel relevant. Einfache print-Ausgaben werden so plattformunabhängig verglichen. Keine Eingabeprompts außer wenn ausdrücklich erwartet.
3. PASS nur wenn **alle** Fälle die erwartete Ausgabe liefern und alle erforderlichen Strukturregeln erfüllt sind. FAIL bei falscher Ausgabe, Syntax-/Laufzeitfehler, Zeitlimit oder Ausgabelimit des Lernprogramms. CANCELLED bei Benutzereingriff; UNAVAILABLE bei Runner-/Plattform-/Infrastrukturfehler, fehlender Grading-Fähigkeit oder Startfehler des Workers. Abbruch und Infrastrukturfehler sind niemals Kompetenzmängel. Ein Lernprogramm, das Wartezeit überschreitet, kann nach Erläuterung erneut versucht werden; kein endgültiges Urteil. Ein Testdurchlauf zählt als eine praktische Beobachtung, nicht viele unabhängige Kompetenzbelege.
4. Rückmeldung einzeln je Test, bei Bedarf erwartete/erhaltene Ausgabe, verständliche Fehlermeldung, Hintstufen und danach freiwillige Referenzlösung. In Platzierungsmodus keine Hinweise oder Ergebnisdetails bis die Entscheidung gespeichert ist; nur Aufgabe abbrechen/überspringen. Nach Sichtung der Erklärung gilt der betreffende Aufgaben-/Fragenpool als gesehen.
5. Erst nach bestandenem unabhängigen Testlauf ohne Hilfen wird praktische Beherrschung angenommen. Bei freien Aufgaben darf eine Lösung verschieden aussehen. Für frühe feste Ausgaben ohne variable Eingaben bleibt die Beobachtung schwächer; dies wird transparent als vorläufige Einstufung behandelt. Für variable Aufgaben prüfen mehrere Fälle einschließlich Grenzen, leerer Eingaben oder negativer Zahlen soweit in Aufgabenstellung erlaubt.

## Lernpfad und deterministische Einstufung

Einstieg: Auswahl „Von Null beginnen“ (Standard) oder „Vorkenntnisse prüfen“; Selbsteinschätzung dient Komfort (Wahl), ist kein Kompetenzbeleg. Optional jederzeit manuell überspringen/erneut lernen; keine zwingende Sperre für erfahrene Nutzer. Kursfortschritt unterscheidet Lernstand, Vorschlag und manuelle Navigation.

Zustand je Modul:
- NEW: keine verwertbare Beobachtung
- LEARNING: gestartet, Übungen/Hinweise, aber keine unabhängige Beherrschungsbeobachtung
- PLACED: vorläufige Empfehlung zum Überspringen durch Einstufung
- MASTERED: Lerncheckpoint ohne Hilfen und Konzeptfrage bestanden oder eine frische gleichwertige Wiederholungsprüfung bestanden
- REVIEW: unvollständige/widersprüchliche/alte Belege, Hilfen benutzt, Fehlversuch; Wiederholung anbieten
- MANUAL_SKIP: Nutzer überspringt ausdrücklich; keine Beherrschungsannahme. Wird beim nächsten unabhängigen Nachweis normal aktualisiert.

Status ist kein offizielles Leistungszertifikat. Speichere pro Beobachtung: course_id/version, module_id, item_id, attempt_id, source (placement/checkpoint/review/practice), outcome, hint_count, Lösung/Erklärung-geöffnet (bool), UTC-Zeit, Testlauf-Status; optional Fehlertyp und vom Lernenden gesetzter Flüchtigkeitsmarker. Kein Cloud-Upload, keine Klardaten im öffentlichen Kurs. Persistenz und Migration sind Teil der Anwendungsintegration. Kein privater Gerätepfad im Kurs.

### Entscheidungstabelle für Platzierung und Lernnachweis

| Richtige Konzeptfrage? | Praktische Aufgabe | Hilfen/Lösung vorher? | Zustand | Routing |
|---|---|---|---|---|
| ja | PASS | nein, beide frisch | PLACED (Platzierung) / MASTERED (Checkpoint oder Wiederholung) | nächste Voraussetzung prüfen |
| ja | FAIL | beliebig | REVIEW | passendes Modul empfehlen |
| nein | PASS | beliebig | REVIEW | Konzept wiederholen, neue Beobachtung |
| nein | FAIL | beliebig | REVIEW | beim Modul lernen |
| unbekannt/übersprungen | beliebig | beliebig | REVIEW oder NEW bei keinem Beleg | kein automatisches Überspringen |
| beliebig | CANCELLED/UNAVAILABLE | beliebig | REVIEW oder NEW bei keinem Beleg | Ursache erklären/Retest; nicht als FAIL buchen |
| ja | PASS | ja/Pool schon gesehen | REVIEW | frische alternative Aufgabe/Frage oder Lernen |

Ein PASS mit mehrmaligem Raten oder nach Lösungseinblick zählt nicht als unabhängiges Ergebnis. Jede gezeigte Erklärung/Referenzlösung verbraucht den jeweiligen Pool-Eintrag für die Einstufung. Erstversuche sind getrennt von wiederholten Übungen zu protokollieren. Flüchtigkeitsmarker setzt das Urteil nicht herauf; bietet Retest an. Bei vollständiger Einstufung werden Module in order durchlaufen und nach erster Unsicherheit die betreffende Modulposition angeboten. Ein fehlendes Prerequisite verhindert automatisches Überspringen abhängiger Module; tatsächlicher Zugriff bleibt manuell möglich. Für gemischte Vorkenntnisse kann der Nutzer spätere Module einzeln testen, ohne dass ein früheres Loch überschrieben wird.

Algorithmen (offline, deterministic; kein Zufall, keine Netzwerk-/AI-Abhängigkeit):

- route: innerhalb topologischer Reihenfolge erstes Modul, dessen Zustand nicht PLACED/MASTERED ist und dessen Voraussetzungen PLACED/MASTERED sind; stimmt keine Voraussetzungskette, nächstes frühestes unbeherrschtes Modul. Falls alle PLACED/MASTERED: Projekt und Wiederholung empfehlen, keine automatische Zertifizierung. MANUAL_SKIP beeinflusst die gewählte Anzeige, **nicht** die Kompetenzempfehlung.
- Erweitertes Lernen: die Frage `placement_question` kann alternativ beim regulären Checkpoint gestellt werden, falls ungesehen. Bei zuvor gezeigter Frage `retest_question` nutzen; sind beide sichtbar/beantwortet/erklärt, kein unabhängiges Konzeptgutachten mehr im aktuellen Pool. Regulärer Checkpoint nach Einstufung, sofern noch unbenutzt. Für erneute unabhängige Prüfung nach Lernen `review`-Aufgabe und `retest_question`, sofern beide frisch und ohne Hilfen. Falls ein Pool erschöpft ist, REVIEW behalten, Nutzer darf manuell fortfahren; neuer unabhängiger Inhalt benötigt neue versionierte Item-IDs. Keine wiederverwendeten richtigen Antworten als frischen Nachweis ausgeben.
- PLACED wird nicht mit MASTERED verwechselt. Zeige Hinweis „Vorkenntnisse vorläufig bestätigt“ und biete optional eine frische Checkpointprüfung an. REVIEW-Prüfung z. B. bei bewusstem Start einer Wiederholung, nach 7 Tagen für PLACED, nach 30 Tagen für MASTERED (Anker letzte bestätigte unabhängige Beobachtung, UTC-Kalendertage); verstrichene Frist ändert die Empfehlung, löscht aber keine Belege. Wenn frischer Pool fehlt, freiwillige Übung ohne Heraufstufung. Keine zeitliche Begrenzung zum Lernen.
- Ein Infrastrukturausfall oder Abbruch überschreibt keinen bereits erreichten PLACED/MASTERED-Status; separaten offenen Retestbedarf markieren. Neue unabhängige Fehlbeobachtung bei alter Beherrschung führt zu REVIEW, positive Wiederholung kann später neuerlich MASTERED ergeben.

### Kontraktumfang / bewusst offen

Die mitgelieferten Referenztests prüfen die Lehrbeispiele und Aufgaben, nicht den produktiven Parser oder UI-Runner. Die Kandidatenentscheidung ist in `validation/validate_candidate.py` als kleine reine Referenzfunktion mit Testfällen reproduzierbar. Bei der Integration ist zu prüfen: bestehende v1-Aufgaben funktionieren unverändert, Zugriff/Überspringen und persistenter Lernstand funktionieren, formatiertes Feedback ist korrekt, Abbruch funktioniert, Plattformgrenzen sind sichtbar und Tests laufen in der GUI. Die Laufzeit darf nicht behaupten, eine erfolgreiche AST-Prüfung isoliere Code. Fortschritts-Backup/Export, barrierefreie Darstellung und neue Übungen bei erschöpftem Prüfungspool sind Folgeaufgaben.

Nicht enthalten: SPS-spezifische personalisierte Beispiele, Dateizugriff als Übung (Runtime-Regel ausstehend), OOP, GUI, externe Pakete, Git, fortgeschrittenes Debugging oder weitere Programmiersprachen. Diese sind Erweiterungen nach Grundlagen, keine Voraussetzung der Anfängerzertifizierung. Kein Anspruch auf Abschlussbewertung außerhalb des Kurses.
