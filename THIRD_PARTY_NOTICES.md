# Drittanbieter

GitDone-eigener Quellcode steht unter Apache-2.0. Abhängigkeiten behalten ihre jeweiligen Lizenzen.
Der Desktop verwendet PySide6 und Qt. Lizenztexte und Hinweise sind über https://doc.qt.io/qtforpython-6/licenses.html erreichbar.
CPython verwendet die Python Software Foundation License, siehe https://docs.python.org/3/license.html.
Bei einer späteren Binärdistribution müssen die tatsächlich gebündelten Lizenztexte, Urheberhinweise und gegebenenfalls erforderliche Angebote enthalten sein.
Der portable Windows-Build kopiert die mit den verwendeten Distributionen ausgelieferten Lizenztexte nach licenses und behält die CPython-Lizenz im Laufzeitordner. build-info.json nennt die tatsächlich gebündelten Versionen.
PyInstaller (GPL mit Bootloader-Ausnahme) und seine Hooks werden beim Paketbau verwendet. Ihre mitgelieferten Lizenztexte sind ebenfalls enthalten.


Die Kursvalidierung verwendet jsonschema (MIT). Abhängigkeiten enthalten attrs (MIT), referencing (MIT), jsonschema-specifications (MIT), rpds-py (MIT) und typing-extensions (PSF-2.0). Die tatsächlich ausgelieferten Versionen und Lizenztexte sind bei Binärpaketen beizulegen.

Der optionale Rezept-Patch für CPython 3.14.10 bezieht sich auf python-for-android (MIT). Der zugehörige Upstream-Lizenztext liegt unter packaging/android/spike/python-for-android-LICENSE.txt.

Die Qt-Wheels 6.12.1 deklarieren LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only, enthalten aber lediglich den kommerziellen Hinweistext. packaging/qt ergänzt daher die Lizenztexte des offiziellen, auf Version und Commit festgelegten Qt-for-Python-Quellstands. Das Quellmanifest enthält Herkunft und SHA-256 jedes Textes; der Windows-Build prüft diese Hashes und liefert Texte sowie Quellverweise mit.

Der Android-Core-Build verwendet Rust 1.100.1 und Maturin 1.16.0 f�r rpds-py 2026.9.1. Die durch Cargo.lock festgelegten Crate-Lizenzdateien und die Texte des verwendeten Rust-Toolchains werden im Zielpaket unter gitdone_dependency_licenses mit Quellen-/Hashmanifesten mitgef�hrt. Die Wheel-Lizenzdateien bleiben ebenfalls erhalten. Der zus�tzliche Qt-Service-Loader-Patch bezieht sich auf den bereits genannten MIT-lizenzierten python-for-android-Quellstand.
