"""Strikt validierter, kuratierter Offline-Kurs."""
from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError
from .courses import Exercise
from .languages import LANGUAGES

ROOT = Path(__file__).resolve().parents[1]

@dataclass(frozen=True)
class Curriculum:
    id: str
    version: str
    title: str
    language: str
    modules: tuple[dict, ...]
    competencies: tuple[dict, ...] = ()

    def exercise(self, data):
        return Exercise(
            id=data["id"], language=self.language, title=data["title"],
            description=data["prompt"],
            cases=tuple((case["stdin"], case["stdout"]) for case in data["tests"]),
            comparison=data["comparison"], starter=data["starter"],
            hints=tuple(data["hints"]), solution=data["reference_solution"],
            timeout_ms=data["timeout_ms"], max_output_bytes=data["max_output_bytes"],
            structural_requirements=tuple(data.get("structural_requirements", ())),
            role=data["role"], course_version=self.version,
        )

    def example(self, lesson):
        example = lesson["example"]
        return Exercise(lesson["id"], self.language, lesson["title"], lesson["explanation"],
                        ((example["stdin"], example["stdout"]),),
                        comparison="exact-lines-lf", starter=example["source"], course_version=self.version)

def load_curriculum(path=None, manifest=None):
    manifest = manifest or LANGUAGES.course_manifests()[0]
    path = path or manifest.path
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    schema = json.loads((ROOT / "design/course-schema-v2.json").read_text(encoding="utf-8"))
    try:
        Draft202012Validator(schema).validate(data)
    except ValidationError as error:
        raise ValueError(f"Ungültiger Kurs bei {list(error.absolute_path)}: {error.message}") from error
    if data["course_id"] != manifest.id or data["language"] != manifest.language or data["locale"] != manifest.locale:
        raise ValueError("Kurs gehört nicht zum registrierten Sprachmodul")
    if data["schema_version"] != manifest.schema_version:
        raise ValueError("Kursformat passt nicht zum registrierten Manifest")
    competencies = data.get("competencies", [])
    skill_ids = [item["id"] for item in competencies]
    if len(set(skill_ids)) != len(skill_ids):
        raise ValueError("Doppelte Kompetenz-ID")
    if any(not item.startswith(data["language"] + ".") for item in skill_ids):
        raise ValueError("Kompetenz gehört nicht zum Sprachmodul")
    seen = {data["course_id"]}
    completed = set()
    for order, module in enumerate(data["modules"], 1):
        if module["order"] != order or not set(module["prerequisites"]) <= completed:
            raise ValueError("Ungültige Reihenfolge oder Voraussetzungen")
        if not module["id"].startswith(data["course_id"] + "."):
            raise ValueError("Modul-ID gehört nicht zum Kurs")
        declared = module.get("competency_ids", [])
        if competencies and (not declared or not set(declared) <= set(skill_ids)):
            raise ValueError("Unbekannte Kompetenzreferenz")
        roles = Counter(task["role"] for task in module["exercises"])
        if roles != {"practice": 2, "checkpoint": 1, "placement": 1, "review": 1}:
            raise ValueError("Aufgabenrollen fehlen oder sind doppelt")
        for task in module["exercises"]:
            inputs = [case["stdin"] for case in task["tests"]]
            if len(set(inputs)) != len(inputs):
                raise ValueError("Doppelte Testeingaben")
        questions = (module["placement_question"], module["retest_question"])
        if questions[0]["prompt"] == questions[1]["prompt"]:
            raise ValueError("Einstufungs- und Wiederholungsfrage müssen verschieden sein")
        for question in questions:
            if question["correct"] >= len(question["choices"]):
                raise ValueError("Ungültige richtige Antwort")
        items = [module] + module["lessons"] + module["exercises"] + list(questions)
        for item in items:
            if item["id"] in seen:
                raise ValueError(f"Doppelte ID {item['id']}")
            if item is not module and not item["id"].startswith(module["id"] + "."):
                raise ValueError("Aufgaben-ID gehört nicht zum Modul")
            seen.add(item["id"])
        completed.add(module["id"])
    return Curriculum(data["course_id"], manifest.version, data["title"],
                      data["language"], tuple(data["modules"]), tuple(competencies))
