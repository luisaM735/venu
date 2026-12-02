"""FR-05 threshold boundaries and the FR-06/FR-11 retry limit."""

import pytest

from app.routing import MAX_RETRIES, after_failure, route_by_confidence


@pytest.mark.parametrize(
    "confidence, expected",
    [
        (0.69, "clarify"),
        (0.6999, "clarify"),
        (0.70, "result"),  # exactly at threshold counts as a likely match
        (0.71, "result"),
        (0.0, "clarify"),
        (1.0, "result"),
    ],
)
def test_threshold_boundaries(confidence, expected):
    assert route_by_confidence(confidence, threshold=0.70) == expected


def test_retry_limit_is_two():
    assert MAX_RETRIES == 2


def test_failures_lead_to_fallback_after_two_retries():
    assert after_failure(1) == ("clarify", 2)  # first failure: not a retry yet
    assert after_failure(2) == ("clarify", 1)  # retry 1 failed
    assert after_failure(3) == ("fallback", 0)  # retry 2 failed → fallback


def test_failure_count_must_be_positive():
    with pytest.raises(ValueError):
        after_failure(0)
