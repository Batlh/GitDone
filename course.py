"""Kompatible Einstiegspunkte des ersten Desktop-Prototyps."""
from pathlib import Path
from learning_studio.courses import load_exercise, evaluate
from learning_studio.storage import Progress

EXERCISE = load_exercise(Path(__file__).parent / 'courses/python/de/current_monitor.json')
CASES = EXERCISE.cases
