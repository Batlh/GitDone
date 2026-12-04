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

## Buildozer 1.6.0 startup helper

Der Build f�gt sitecustomize.py aus Buildozer 1.6.0 hinzu. Gepr�fter SHA-256 ist 1b807ba58df0b2ad79557e4ef08da39575d1e9db92fed0970060ea3c51b8ae3a. Herkunft ist das offizielle PyPI-Quellpaket https://pypi.org/project/buildozer/1.6.0/ mit SHA-256 ad33ae18c3476ae131743f9b5df124936e64c199722e54a15838c952b9115381. Der mitgelieferte Lizenztext folgt.

Copyright (c) 2010-2017 Kivy Team and other contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.

Der Android-QA-Build liefert eine zur ver�ffentlichten Shiboken-Bibliothek passende gemeinsame C++-Laufzeit aus dem offiziellen Android NDK 30.0.16248370. Die vollst�ndige NDK-NOTICE-Datei, Quellversion und Download-/Dateihashes werden im privaten App-Payload unter licenses/ndk-runtime-* mitgef�hrt. Die NOTICE ist konservativ vollst�ndig; sie behauptet nicht, dass alle NDK-Komponenten Bestandteil der App sind.


## Linux portable runtime

The Linux x86_64 QA package builds its learner CPython 3.14.10 runtime from the official Python.org source archive, SHA-256 9e4996c19ae5a3df31f10c37723661f71d3455d73bd005f79df7098e5cc13192. Source license/copyright notices are retained under licenses/CPython-source and the PSF license is also included in the runtime folder. PySide/Qt and Python distribution notices use the same verified collector as the Windows package. Bundled Linux system-library copyright texts, package versions, original source-file hashes and the referenced common license texts are included under licenses/system and build-info.json. GNU libc and the system loader remain target-system prerequisites. The core application remains Apache-2.0; dependencies retain their respective licenses.
