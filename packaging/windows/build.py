"""Build and relocate-test the Windows x64 portable artifact on a native runner."""
import argparse
import hashlib
from importlib.metadata import distribution
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[2]
VERSION = "3.14.10"
RUNTIME_URL = f"https://www.python.org/ftp/python/{VERSION}/python-{VERSION}-embed-amd64.zip"
RUNTIME_SHA = "90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159"
DISTRIBUTIONS = ("PySide6-Essentials", "shiboken6", "jsonschema", "attrs",
                 "jsonschema-specifications", "referencing", "rpds-py", "typing-extensions",
                 "pyinstaller", "pyinstaller-hooks-contrib")


def unpack(archive, destination):
    with zipfile.ZipFile(archive) as source:
        if source.testzip() is not None:
            raise ValueError("Invalid ZIP CRC")
        for entry in source.infolist():
            target = (destination / entry.filename).resolve()
            if not target.is_relative_to(destination.resolve()):
                raise ValueError("Unsafe ZIP path")
        source.extractall(destination)


def pack(bundle, archive):
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as target:
        for path in sorted(bundle.rglob("*")):
            if path.is_file():
                target.write(path, path.relative_to(bundle.parent).as_posix())
    with zipfile.ZipFile(archive) as target:
        if target.testzip() is not None:
            raise ValueError("Invalid portable ZIP CRC")


def licenses(bundle, qt_source_supplements=()):
    for name in ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"):
        shutil.copy2(ROOT / name, bundle / name)
    qt_source = ROOT / "packaging/qt"
    manifest = json.loads((qt_source / "source-manifest.json").read_text(encoding="utf-8-sig"))
    for entry in manifest["files"]:
        source = qt_source / "LICENSES" / entry["file"]
        if hashlib.sha256(source.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError("Qt source license hash mismatch")
    shutil.copytree(qt_source, bundle / "licenses/Qt-for-Python-source")
    (bundle / "licenses/SOURCE-LINKS.txt").write_text(
        "Qt for Python 6.12.1 (PySide6 and Shiboken6)\n"
        "https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.12.1\n"
        "https://download.qt.io/official_releases/QtForPython/pyside6/\n"
        "Qt 6.12.1 source and third-party notices\n"
        "https://code.qt.io/cgit/qt/qtbase.git/tag/?h=v6.12.1\n"
        "https://doc.qt.io/qt-6/licenses-used-in-qt.html\n"
        "Qt for Python license information\n"
        "https://doc.qt.io/qtforpython-6/licenses.html\n"
        "The LGPL/GPL texts in Qt-for-Python-source supplement the wheel notices.\n"
        "Qt libraries are dynamically loaded from _internal/PySide6.\n"
        "Replacement libraries must match the platform and binary interface.\n",
        encoding="utf-8")
    versions = {}
    for name in DISTRIBUTIONS:
        dist = distribution(name)
        versions[name] = dist.version
        count = 0
        for entry in dist.files or ():
            parts = Path(entry).parts
            if not (any(part.lower() == "licenses" for part in parts)
                    or Path(entry).name.lower().startswith(("license", "copying", "notice"))):
                continue
            source = Path(dist.locate_file(entry))
            if source.is_file():
                target = bundle / "licenses" / name / Path(entry)
                if not target.resolve().is_relative_to((bundle / "licenses").resolve()):
                    raise ValueError("Unsafe license path")
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
                count += 1
        if not count and name in qt_source_supplements:
            # Official Linux 6.12.1 wheels contain no license-text files. Accept
            # only this explicitly qualified component/version and the complete
            # source-license set whose hashes were validated above. Windows keeps
            # its original strict wheel-file policy by default.
            if name not in {"PySide6-Essentials", "shiboken6"} or dist.version != "6.12.1" or manifest["version"] != "6.12.1":
                raise ValueError("Unqualified Qt source-license supplement")
            target = bundle / "licenses" / name
            target.mkdir(parents=True, exist_ok=True)
            metadata_text = dist.read_text("METADATA")
            if not metadata_text:
                raise ValueError("Missing original wheel METADATA")
            (target / "WHEEL-METADATA.txt").write_text(metadata_text, encoding="utf-8")
            (target / "SOURCE-LICENSES.json").write_text(json.dumps({
                "component": name, "version": dist.version,
                "source_component": manifest["component"], "source_commit": manifest["commit"],
                "license_directory": "../Qt-for-Python-source/LICENSES",
                "license_files": manifest["files"],
                "reason": "Official Linux wheel contains no license-text files; exact source texts are bundled and verified"
            }, indent=2) + "\n", encoding="utf-8")
            count = len(manifest["files"])
        if not count:
            raise ValueError(f"Missing bundled licenses for {name}")
    return versions


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output.resolve()
    if sys.platform != "win32" or sys.maxsize <= 2**32 or sys.version_info[:3] != (3, 14, 10):
        raise SystemExit("Native Windows x64 CPython 3.14.10 required")
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="gitdone-build-", dir=output.parent) as temp:
        work = Path(temp)
        runtime_zip = work / "python.zip"
        urllib.request.urlretrieve(RUNTIME_URL, runtime_zip)
        if hashlib.sha256(runtime_zip.read_bytes()).hexdigest() != RUNTIME_SHA:
            raise ValueError("CPython runtime hash mismatch")
        command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir",
                   "--windowed", "--name", "gitdone", "--icon", str(ROOT / "assets/icon/gitdone.ico"),
                   "--distpath", str(work / "dist"), "--workpath", str(work / "build"),
                   "--specpath", str(work), "--collect-data", "jsonschema_specifications",
                   "--collect-data", "jsonschema"]
        for source, target in (("courses", "courses"), ("assets", "assets"),
                               ("design/course-schema-v2.json", "design")):
            command.extend(["--add-data", f"{ROOT / source}{os.pathsep}{target}"])
        command.append(str(ROOT / "studio.py"))
        subprocess.run(command, cwd=ROOT, check=True)
        bundle = work / "dist/gitdone"
        unpack(runtime_zip, bundle / "_internal/runtime")
        versions = licenses(bundle)
        metadata = {"commit": os.environ.get("GITHUB_SHA", "local"), "platform": "windows-x64",
                    "python": VERSION, "distributions": versions, "runtime_url": RUNTIME_URL,
                    "runtime_sha256": RUNTIME_SHA, "relocated_entrypoint_test": "PENDING"}
        info = bundle / "build-info.json"
        info.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        (bundle / "START.txt").write_text(
            "GitDone Windows x64\n\nZIP vollstaendig entpacken und gitdone.exe starten.\n"
            "Der Ordner _internal gehoert zur Anwendung.\n"
            "Kurse und Python-Laufzeit sind enthalten. Lernbetrieb offline.\n"
            "Persoenlicher Fortschritt wird unter %LOCALAPPDATA%/GitDone gespeichert.\n"
            "Testartefakt ohne Windows-Codesignatur.\n", encoding="utf-8")
        archive = output / "gitdone-windows-x64-portable.zip"
        pack(bundle, archive)
        relocated = work / "relocated"
        unpack(archive, relocated)
        isolated = work / "profile"
        isolated.mkdir()
        env = {key: value for key, value in os.environ.items() if key.lower() in {"systemroot", "windir"}}
        env.update(QT_QPA_PLATFORM="offscreen", LOCALAPPDATA=str(isolated), TEMP=str(isolated), TMP=str(isolated))
        runtime = relocated / "gitdone/_internal/runtime/python.exe"
        subprocess.run([str(runtime), "-I", "-X", "utf8", "-c",
                        "import sys; assert sys.version_info[:3] == (3,14,10)"],
                       cwd=relocated, env=env, check=True, timeout=15)
        selftest_report = isolated / "selftest.json"
        subprocess.run([str(relocated / "gitdone/gitdone.exe"), "--self-test",
                        "--self-test-report", str(selftest_report)],
                       cwd=relocated, env=env, check=True, timeout=45)
        details = json.loads(selftest_report.read_text(encoding="utf-8"))
        if any(details.get(key) != "PASS" for key in ("status", "stop_before_timeout", "next_task_grading")):
            raise ValueError("Live stop / next-task gate failed")
        metadata["desktop_selftest"] = details
        metadata["relocated_entrypoint_test"] = "PASS"
        info.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        pack(bundle, archive)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        (output / "SHA256SUMS.txt").write_text(f"{digest}  {archive.name}\n", encoding="ascii")
        print(f"PASS relocated GUI, bundled runtime and course grading; {archive.stat().st_size} bytes; SHA256 {digest}")


if __name__ == "__main__":
    main()
