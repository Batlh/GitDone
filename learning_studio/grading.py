"""Didaktische Strukturprüfung. Sie isoliert ausgeführten Code nicht."""
import ast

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

def compare_output(actual, expected, comparison):
    if comparison == "legacy":
        return actual.rstrip("\r\n") == expected
    if comparison != "exact-lines-lf":
        raise ValueError("Unbekannter Ausgabevergleich")
    return actual.replace("\r\n", "\n").replace("\r", "\n") == expected
