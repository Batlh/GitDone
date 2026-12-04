"""Python-spezifischer Editor, Syntax, Worker-Aufruf und didaktische Bewertung."""
import ast
import io
import json
import keyword
import os
from pathlib import Path
import sys
import tokenize
from ..languages import Capability, Command, CourseManifest, EditorSpec, Preflight, current_platform
from ..grading import compare_output


def ast_check(source: str, requirements: list[dict[str, str]]) -> bool:
    """Didactic syntactic predicates only (not an isolation or security check)."""
    tree = ast.parse(source)
    nodes = list(ast.walk(tree))
    calls = [n for n in nodes if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)]
    funcs = [n for n in nodes if isinstance(n, ast.FunctionDef)]
    for req in requirements:
        kind, name = req["kind"], req["name"]
        if kind == "assignment":
            targets = [t for n in nodes if isinstance(n, ast.Assign) for t in n.targets]
            targets += [n.target for n in nodes if isinstance(n, ast.AnnAssign)]
            hit = any(isinstance(t, ast.Name) and t.id == name for t in targets)
        elif kind == "call-name":
            hit = any(n.func.id == name for n in calls)
        elif kind == "call-argument-name":
            hit = any(n.func.id == req["call"] and any(isinstance(a, ast.Name) and a.id == name for a in n.args) for n in calls)
        elif kind == "binary-operation":
            hit = any(isinstance(n, ast.BinOp) and type(n.op).__name__ == name for n in nodes)
        elif kind == "function-definition":
            hit = any(n.name == name for n in funcs)
        elif kind == "function-return":
            hit = any(n.name == name and any(isinstance(v, ast.Return) and v.value is not None for v in ast.walk(n)) for n in funcs)
        elif kind == "import-module":
            hit = any(isinstance(n, ast.Import) and any(a.name == name for a in n.names) for n in nodes)
        else:
            raise ValueError(f"unknown predicate: {kind}")
        if not hit:
            return False
    return True

class PythonSyntax:
    def spans(self, text, previous_state=-1):
        spans = []
        prefix = 0
        state = 0
        delimiters = {1: '"""', 2: "'''"}
        if previous_state in delimiters:
            delimiter = delimiters[previous_state]
            end = text.find(delimiter)
            if end < 0:
                return [(0, len(text), "string")], previous_state
            prefix = end + 3
            spans.append((0, prefix, "string"))
        segment = text[prefix:]
        try:
            for token in tokenize.generate_tokens(io.StringIO(segment).readline):
                if token.type == tokenize.NAME and token.string in keyword.kwlist:
                    role = "keyword"
                elif token.type == tokenize.NUMBER:
                    role = "number"
                elif token.type == tokenize.STRING:
                    role = "string"
                elif token.type == tokenize.COMMENT:
                    role = "comment"
                else:
                    continue
                spans.append((prefix + token.start[1], token.end[1] - token.start[1], role))
        except tokenize.TokenError as error:
            if "multi-line string" in str(error):
                column = error.args[1][1]
                delimiter = segment[column:column + 3]
                if delimiter in delimiters.values():
                    state = 1 if delimiter == delimiters[1] else 2
                    spans.append((prefix + column, len(segment) - column, "string"))
        except (IndentationError, SyntaxError):
            pass
        return spans, state

class PythonGrader:
    def preflight(self, source, requirements):
        try:
            if not ast_check(source, requirements):
                return Preflight("FAIL", "Prüfe die in der Aufgabe verlangten Sprachkonstrukte.")
        except SyntaxError as error:
            return Preflight("FAIL", f"SyntaxError in Zeile {error.lineno}: {error.msg}")
        except (ValueError, KeyError, TypeError) as error:
            return Preflight("UNAVAILABLE", str(error))
        return Preflight()

    def compare(self, actual, expected, comparison):
        return compare_output(actual, expected, comparison)

class PythonLanguage:
    api_version = 1
    module_version = "1.0.0"
    id = "python"
    name = "Python"
    runtime_id = "cpython.desktop.v1"
    grader = PythonGrader()
    editor = EditorSpec(".py", 4, PythonSyntax())

    def __init__(self):
        root = Path(__file__).resolve().parents[2]
        data = json.loads((root / "courses/python/manifest.json").read_text(encoding="utf-8"))
        if data["language"] != self.id or data["module_api_version"] != self.api_version or data["module_version"] != self.module_version:
            raise ValueError("Unpassendes Sprachmodul-Manifest")
        self.courses = tuple(CourseManifest(
            id=item["id"], language=self.id, version=item["version"], title=item["title"],
            locale=item["locale"], path=root / item["path"], schema_version=item["schema_version"],
            manifest_version=data["manifest_version"],
        ) for item in data["courses"])
        if any(not course.path.resolve().is_relative_to(root) for course in self.courses):
            raise ValueError("Gebündelter Kurs liegt außerhalb des Anwendungspakets")

    def runtime_executable(self, platform=None):
        if not getattr(sys, "frozen", False):
            return Path(sys.executable)
        base = getattr(sys, "_MEIPASS", None)
        if base is None or not Path(base).is_absolute():
            return None
        platform = platform or current_platform()
        relative = {"windows": Path("runtime/python.exe"),
                    "linux": Path("runtime/bin/python3.14")}.get(platform)
        if relative is None:
            return None
        executable = Path(base) / relative
        try:
            if not executable.resolve().is_relative_to(Path(base).resolve()):
                return None
            if not executable.is_file() or (platform == "linux" and not os.access(executable, os.X_OK)):
                return None
        except (OSError, RuntimeError):
            return None
        return executable

    def capability(self, platform):
        if platform == "android":
            from ..android_native import availability
            available, reason = availability()
            return Capability(available, reason)
        if getattr(sys, "frozen", False) and platform not in {"windows", "linux"}:
            return Capability(False, "Für dieses Anwendungspaket ist keine passende Sprachlaufzeit gebündelt.")
        if getattr(sys, "frozen", False) and self.runtime_executable(platform) is None:
            return Capability(False, "Die mitgelieferte Sprachlaufzeit ist in diesem Paket noch nicht verfügbar.")
        if platform in {"windows", "linux", "macos"}:
            return Capability(True)
        return Capability(False, f"Python-Ausführung auf {platform} ist noch nicht verfügbar.")

    def prepare(self, source, workspace):
        capability = self.capability(current_platform())
        if not capability.available:
            raise ValueError(capability.reason)
        if current_platform() == "android":
            from ..languages import ServiceRequest
            return ServiceRequest("python.p4a.service.v1", source)
        script = workspace / "uebung.py"
        script.write_text(source, encoding="utf-8")
        return Command(str(self.runtime_executable()), ("-I", "-X", "utf8", "-u", str(script)))
