"""Versioniertes Kursformat für beliebige Programmiersprachen."""
from dataclasses import dataclass
from pathlib import Path
import json

@dataclass(frozen=True)
class Exercise:
    id: str
    language: str
    title: str
    description: str
    cases: tuple[tuple[str, str], ...]
    comparison: str = "legacy"
    starter: str = ""
    hints: tuple[str, ...] = ()
    solution: str = ""
    timeout_ms: int = 3000
    max_output_bytes: int = 16384
    structural_requirements: tuple[dict, ...] = ()
    role: str = "practice"
    course_version: str | None = None


def load_exercise(path: Path) -> Exercise:
    data = json.loads(path.read_text(encoding='utf-8'))
    if data['schema_version'] != 1:
        raise ValueError('Unbekannte Kursformat-Version')
    for field in ('id', 'language', 'title', 'description'):
        if not isinstance(data[field], str) or not data[field].strip():
            raise ValueError(f'Ungültiges Feld: {field}')
    cases = data['cases']
    if not isinstance(cases, list) or not cases:
        raise ValueError('Testfälle fehlen')
    for case in cases:
        if not isinstance(case['stdin'], str) or not isinstance(case['expected'], str):
            raise ValueError('Testfälle müssen Text enthalten')
    return Exercise(data['id'], data['language'], data['title'], data['description'],
                    tuple((case['stdin'], case['expected']) for case in cases))

def evaluate(actual: str, expected: str) -> bool:
    return actual.rstrip('\r\n') == expected
