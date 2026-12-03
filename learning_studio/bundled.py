"""Composition root for reviewed, bundled executable adapters."""
from .languages import Languages
from .adapters.python import PythonLanguage

LANGUAGES = Languages()
LANGUAGES.register(PythonLanguage())
