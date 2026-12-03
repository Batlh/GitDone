# Architektur und Erweiterungen

Der Lernkern unter learning_studio ist GUI-unabhängig. Das Kursformat wird mit jsonschema gegen das mitgelieferte Schema geprüft. Diese zusätzliche Abhängigkeit muss für Android gesondert paketiert und getestet werden.
Kurse beschreiben Sprache, Aufgabe, Eingaben und erwartete Ergebnisse als versioniertes JSON.
Der Desktop lädt diese Angaben und verwendet das passende registrierte Sprachmodul.
Sprachmodule implementieren Language.prepare und liefern einen ausführbaren Befehl für einen frischen Arbeitsordner.
Damit können beispielsweise JavaScript oder kompilierte Sprachen eigene Runner und Runtimes ergänzen.
Derzeit ist ausschließlich Python implementiert. Compiler, Runtime-Auslieferung und mehrstufige Builds sind pro Sprache zu entwickeln und zu prüfen.
Bewertung und SQLite-Lernstand verwenden Aufgaben-IDs unabhängig vom Frontend.
Die Desktop-Prozesssteuerung bleibt im Qt-Frontend. Android benötigt eine eigene abbrechbare Prozesssteuerung.
Bestehender Lernstand aus dem ersten Prototyp wird beim Öffnen übernommen.

## Grenzen und nächste Schritte

Der Desktop lädt den versionierten Anfängerkurs mit zwölf Modulen. Das bisherige v1-Aufgabenformat und dessen Lernstand bleiben separat kompatibel.
Worker haben die Rechte des aufrufenden Kontos. Stoppen beendet bisher nur den direkten Prozess.
Ein paketierter Desktop benötigt eine separate Interpreter-Laufzeit. sys.executable verweist in einem PyInstaller-Paket auf die Anwendung.
Ein Desktop-Release wird erst nach Prüfung der mitgelieferten Laufzeit bereitgestellt.
Android-Frontend, Runtime-Spike, Geräteprüfung und signierte APK stehen aus.
