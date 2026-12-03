"""Deterministische Lernempfehlung auf Basis unabhängiger Beobachtungen."""
import datetime as dt
from typing import Any

QUALIFIED = {"PLACED", "MASTERED"}
STATUS = QUALIFIED | {"NEW", "LEARNING", "REVIEW", "MANUAL_SKIP"}
def decide(previous: str, source: str, concept: bool | None, practical: str, fresh: bool, assisted: bool) -> str:
    """Reference per-attempt decision; caller records canceled/infrastructure retest separately."""
    assert previous in STATUS and source in {"placement", "checkpoint", "review", "practice"}
    assert practical in {"PASS", "FAIL", "CANCELLED", "UNAVAILABLE", "NONE"}
    if source == "practice":
        return previous if previous in QUALIFIED | {"MANUAL_SKIP"} else "LEARNING"
    if practical in {"CANCELLED", "UNAVAILABLE"}:
        return previous if previous in QUALIFIED else ("NEW" if concept is None and previous == "NEW" else "REVIEW")
    if concept is None and practical == "NONE" and previous == "NEW":
        return "NEW"
    if concept is True and practical == "PASS" and fresh and not assisted:
        return "PLACED" if source == "placement" else "MASTERED"
    return "REVIEW"

def route(modules: list[dict[str, Any]], states: dict[str, str]) -> str | None:
    """First unresolved module with qualified prerequisites; fallback earliest unresolved."""
    unresolved = [m for m in modules if states.get(m["id"], "NEW") not in QUALIFIED]
    if not unresolved:
        return None
    return next((m["id"] for m in unresolved if all(states.get(p, "NEW") in QUALIFIED for p in m["prerequisites"])), unresolved[0]["id"])

def due_for_review(status: str, confirmed_utc: dt.date, today_utc: dt.date) -> bool:
    if status not in QUALIFIED:
        return False
    return (today_utc - confirmed_utc).days >= (7 if status == "PLACED" else 30)
