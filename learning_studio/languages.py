"""Versionierte Schnittstellen für vertrauenswürdig gebündelte Sprachmodule."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
import re
import sys

MODULE_API_VERSION = 1

@dataclass(frozen=True)
class Command:
    executable: str
    arguments: tuple[str, ...]

@dataclass(frozen=True)
class ExecutionPlan:
    run: Command
    setup: tuple[Command, ...] = ()

@dataclass(frozen=True)
class ServiceRequest:
    runtime_id: str
    source: str

@dataclass(frozen=True)
class Capability:
    available: bool
    reason: str = ""

@dataclass(frozen=True)
class Preflight:
    outcome: str = "READY"
    message: str = ""

@dataclass(frozen=True)
class EditorSpec:
    extension: str
    indent_width: int
    syntax: SyntaxAdapter

@dataclass(frozen=True)
class CourseManifest:
    id: str
    language: str
    version: str
    title: str
    locale: str
    path: Path
    schema_version: str
    manifest_version: int = 1

class SyntaxAdapter(Protocol):
    def spans(self, text: str, previous_state: int) -> tuple[list[tuple[int, int, str]], int]: ...

class GradingAdapter(Protocol):
    def preflight(self, source: str, requirements: tuple[dict, ...]) -> Preflight: ...
    def compare(self, actual: str, expected: str, comparison: str) -> bool: ...

class Language(Protocol):
    api_version: int
    module_version: str
    id: str
    name: str
    editor: EditorSpec
    grader: GradingAdapter
    courses: tuple[CourseManifest, ...]
    def capability(self, platform: str) -> Capability: ...
    def prepare(self, source: str, workspace: Path) -> Command | ExecutionPlan | ServiceRequest: ...

def current_platform():
    if sys.platform == "android" or hasattr(sys, "getandroidapilevel"):
        return "android"
    return {"win32": "windows", "linux": "linux", "darwin": "macos"}.get(sys.platform, sys.platform)

class Languages:
    def __init__(self):
        self._modules = {}

    def register(self, module: Language):
        if getattr(module, "api_version", MODULE_API_VERSION) != MODULE_API_VERSION:
            raise ValueError("Unbekannte Sprachmodul-API")
        if not re.fullmatch(r"[a-z0-9]+(?:[.-][a-z0-9]+)*", module.id):
            raise ValueError("Ungültige Sprach-ID")
        if module.id in self._modules:
            raise ValueError(f"Sprachmodul bereits registriert: {module.id}")
        # Legacy prepare-only registrations remain usable by existing callers.
        if hasattr(module, "api_version"):
            required = ("module_version", "editor", "grader", "courses", "capability", "prepare")
            if any(not hasattr(module, name) for name in required):
                raise ValueError("Unvollständiger Sprachmodul-Vertrag")
        elif getattr(module, "courses", ()):
            raise ValueError("Kurse benötigen eine explizite Modul-API-Version")
        existing = {course.id for course in self.course_manifests()}
        for course in getattr(module, "courses", ()):
            if not re.fullmatch(r"[a-z0-9]+(?:[.-][a-z0-9]+)*", course.id) or not course.version:
                raise ValueError("Ungültige Kurs-ID oder Kursversion")
            if course.manifest_version != 1 or course.language != module.id:
                raise ValueError("Unpassender Kursmanifest-Vertrag")
            if course.id in existing:
                raise ValueError(f"Kurs-ID mehrfach registriert: {course.id}")
            existing.add(course.id)
        self._modules[module.id] = module

    def get(self, language_id: str) -> Language:
        try:
            return self._modules[language_id]
        except KeyError:
            raise ValueError(f"Sprache noch nicht installiert: {language_id}") from None

    def all(self):
        return tuple(self._modules.values())

    def course_manifests(self):
        return tuple(course for module in self._modules.values() for course in getattr(module, "courses", ()))

    def manifest(self, course_id):
        for course in self.course_manifests():
            if course.id == course_id:
                return course
        raise ValueError("Kurs ist nicht als gebündelter Inhalt registriert")

# Compatibility names are resolved explicitly; course data cannot select Python code.
def __getattr__(name):
    if name == "LANGUAGES":
        from .bundled import LANGUAGES
        return LANGUAGES
    if name == "PythonLanguage":
        from .adapters.python import PythonLanguage
        return PythonLanguage
    raise AttributeError(name)
