"""Sprachmodule liefern die Vorbereitung einer isolierten Ausführung."""
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
import sys

@dataclass(frozen=True)
class Command:
    executable: str
    arguments: tuple[str, ...]

class Language(Protocol):
    id: str
    name: str
    def prepare(self, source: str, workspace: Path) -> Command: ...

class PythonLanguage:
    id = 'python'
    name = 'Python'

    def prepare(self, source: str, workspace: Path) -> Command:
        script = workspace / 'uebung.py'
        script.write_text(source, encoding='utf-8')
        return Command(sys.executable, ('-I', '-X', 'utf8', '-u', str(script)))

class Languages:
    def __init__(self):
        self._modules = {}

    def register(self, module: Language):
        if module.id in self._modules:
            raise ValueError(f'Sprachmodul bereits registriert: {module.id}')
        self._modules[module.id] = module

    def get(self, language_id: str) -> Language:
        try:
            return self._modules[language_id]
        except KeyError:
            raise ValueError(f'Sprache noch nicht installiert: {language_id}') from None

LANGUAGES = Languages()
LANGUAGES.register(PythonLanguage())
