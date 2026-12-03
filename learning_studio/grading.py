"""Sprachneutraler Ausgabevergleich und kompatibler Python-Einstieg."""

def compare_output(actual, expected, comparison):
    if comparison == "legacy":
        return actual.rstrip("\r\n") == expected
    if comparison != "exact-lines-lf":
        raise ValueError("Unbekannter Ausgabevergleich")
    return actual.replace("\r\n", "\n").replace("\r", "\n") == expected

def ast_check(source, requirements):
    """Kompatibilitätsaufruf für das erste Python-Aufgabenformat."""
    from .adapters.python import ast_check as python_ast_check
    return python_ast_check(source, requirements)
