# Portable Linux-Testausgabe

Der Tests-Workflow baut GitDone nativ auf Ubuntu24.04 x86_64. Diese erste Paketplattform benoetigt glibc2.39 oder neuer und eine passende Desktop-Grafikumgebung. Andere Distributionen, Wayland und andere Architekturen sind nicht durch den Ubuntu-CI-Test freigegeben. Auf dem Windows-Arbeitsrechner wird kein WSL verwendet.

Das Artefakt GitDone-Linux-x86_64-portable enthaelt gitdone-linux-x86_64-portable.tar.gz, SHA256SUMS.txt und linux-build-review.json. Vollstaendig entpacken und gitdone/gitdone starten; _internal bleibt bei der Anwendung. Python muss auf dem Zielrechner nicht installiert sein. Persoenliche Daten liegen getrennt unter ~/GitDone. Dies ist ein Testpaket ohne Release-Veroeffentlichung.

## Laufzeit und Herkunft

Frontend: PyInstaller6.22.3, zugehoerige Hooks2026.10 und die festen Desktop-Abhaengigkeiten aus requirements.txt. Die Lernlaufzeit wird separat aus dem offiziellen CPython3.14.10-Quellarchiv gebaut. Download: https://www.python.org/ftp/python/3.14.10/Python-3.14.10.tgz, gepruefter SHA-2569e4996c19ae5a3df31f10c37723661f71d3455d73bd005f79df7098e5cc13192.

Die Laufzeit liegt unter _internal/runtime/bin/python3.14. Bibliotheken verwenden relative ORIGIN-Suchpfade; keine System-Python-Suche und kein absoluter Buildpfad sind zur Ausfuehrung erforderlich. Python-eigene Tests, Entwicklungsheader/static archives und das separat zu qualifizierende optionale Tcl/Tk-Modul werden nicht mitgeliefert. Die geprueften Standardmodule umfassen unter anderem sqlite3, ssl, ctypes, bz2, lzma, zlib, decimal, compression.zstd, readline und curses. GNU-libc und Systemloader bleiben Bestandteil des Zielsystems. Notwendige weitere native Laufzeitbibliotheken werden mit Herkunft und Paketversion erfasst.

Das Paket enthaelt Kernlizenz/Notice, Wheel-Lizenzen, die gehashten passenden Qt-for-Python-Lizenztexte und Quellverweise, CPython-Quell-Lizenznachweise sowie Copyright-/gemeinsame Lizenztexte der gebuendelten Systembibliotheken. build-info.json nennt Versions-/Quellnachweise, payload-manifest.json die Dateien mit Hashes und relativen Symlinks.

## Verbindliche CI-Pruefung

Die CI erstellt zuerst das wirkliche Archiv, entpackt es an einen anderen Pfad mit Leerzeichen und entfernt den urspruenglichen konfigurierten Laufzeitpfad durch Umbenennen. HOME/Arbeitsverzeichnis sind frisch, PATH leer, PYTHONHOME/PYTHONPATH und Entwicklungsvariablen werden nicht uebernommen. Die eigene Laufzeit muss ihre Version, Standardmodule, Prefix und Python-Suchpfade ausschliesslich aus dem verschobenen Paket beziehen.

Die Testprozesse laufen in einer neuen Linux-Netzwerk-Namespace ohne Internetroute. Der Netzwerktest prueft, dass nur das Loopback-Interface vorhanden und eine ausgehende Verbindung unmoeglich ist. Der normale gebaute App-Einstieg gitdone --self-test startet unter echtem X11/xcb mit Xvfb und bewertet eine Referenzloesung ueber denselben Qt-/Prozesspfad wie beim Benutzer. Es wird kein Quellskript anstelle der gebauten App als Erfolgsnachweis verwendet.

Jeder Fehler oder Timeout verhindert den Upload. Erst nach bestandener Pruefung werden Metadaten/Dateimanifest aktualisiert und das endgueltige Archiv mit SHA-256 hochgeladen. Die bereits geprueften Windows-/Android-Ausgaben bleiben eigene Pakete. Keine Aussage ueber eine OS-Sandbox fuer Lerncode: er hat weiterhin die Rechte des Benutzerkontos.

## Native Wiederholung

Auf dem beschriebenen Linux-Buildhost die CI-Pakete installieren, dann:

```sh
python -m pip install -r requirements.txt -r packaging/linux/requirements-build.txt
xvfb-run -a python packaging/linux/build.py --output ./linux-artifacts
```

Die fuer Netzwerk-Namespace und anschliessenden Benutzerwechsel erforderlichen unshare-Rechte stellt der GitHub-Runner ueber sudo bereit. Eine unabhaengige Nachpruefung des tatsaechlichen Archivs auf weiteren Distributionen folgt separat.

## Qt-Linux-Wheel-Lizenzdateien

Die offiziellen Linux-Wheels6.12.1 fuer PySide6-Essentials und Shiboken6 enthalten keine Lizenztext-Dateien. Der Build akzeptiert dafuer ausschliesslich diese ausdruecklich qualifizierten Komponenten/Versionen mit den bereits gehashten vollstaendigen Lizenztexten aus dem passenden Qt-for-Python-Quellstand. Wheel-METADATA und ein komponentenspezifisches SOURCE-LICENSES.json dokumentieren die Zuordnung, Quelle und Text-Hashes. Fehlende Lizenznachweise anderer Distributionen oder unbekannter Qt-Versionen bleiben ein harter Buildfehler. Die bestehende Windows-Policy wird ohne ausdrueckliche Linux-Option nicht veraendert.
