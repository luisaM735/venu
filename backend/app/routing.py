"""Confidence & Routing Engine (FR-05, FR-06, FR-11; report §7.3).

The 70% rule and the retry limit live here and nowhere else, so they are easy
to audit and test. Changes to this file need human review (report §8.4).
"""

from typing import Literal

MAX_RETRIES = 2

Route = Literal["result", "clarify"]


def route_by_confidence(confidence: float, threshold: float) -> Route:
    """At or above the threshold → show result; below → clarification."""
    return "result" if confidence >= threshold else "clarify"


def after_failure(failures: int) -> tuple[Literal["clarify", "fallback"], int]:
    """Decide what happens after a failed attempt (low confidence or diner reject).

    `failures` counts failed attempts in this session, including the one that
    just happened. The first failure is not a retry; each resubmission after a
    failure is. So: failure 1 → clarify (2 retries left), failure 2 → clarify
    (1 left), failure 3 → both retries used → fallback.

    Returns (next_step, retries_left).
    """
    if failures < 1:
        raise ValueError("failures must be at least 1")
    retries_left = MAX_RETRIES - (failures - 1)
    if retries_left <= 0:
        return "fallback", 0
    return "clarify", retries_left
