"""Per-visitor usage cap: limits lookups, frees up after the window, keeps no stale IPs."""

import uuid

from fastapi.testclient import TestClient

from app.main import app, get_rate_limiter
from app.ratelimit import RateLimiter
from app.sessions import store

client = TestClient(app)


def test_allows_up_to_the_limit_then_blocks():
    limiter = RateLimiter(3, window_seconds=600)
    assert [limiter.allow("1.2.3.4", now=t) for t in (0, 1, 2, 3)] == [True, True, True, False]
    assert limiter.allow("5.6.7.8", now=3)  # other visitors aren't affected


def test_frees_up_after_the_window():
    limiter = RateLimiter(2, window_seconds=600)
    limiter.allow("ip", now=0)
    limiter.allow("ip", now=10)
    assert not limiter.allow("ip", now=599)
    assert limiter.allow("ip", now=601)
    assert limiter.retry_after("ip", now=601) == 10


def test_zero_means_no_cap():
    limiter = RateLimiter(0)
    assert all(limiter.allow("ip", now=t) for t in range(1000))


def test_forgets_visitors_after_the_window():
    limiter = RateLimiter(5, window_seconds=600)
    for i in range(150):
        limiter.allow(f"10.0.0.{i}", now=0)
    for _ in range(60):
        limiter.allow("later", now=1000)  # call 200 triggers a sweep
    assert len(limiter) == 1


def test_api_returns_429_without_using_a_retry():
    app.dependency_overrides[get_rate_limiter] = lambda: limiter
    limiter = RateLimiter(1)
    sid = uuid.uuid4().hex
    body = {"session_id": sid, "input_type": "text", "text": "moonlight dragon bowl"}
    assert client.post("/api/identify", json=body).json()["retries_left"] == 2
    r = client.post("/api/identify", json=body)
    assert r.status_code == 429
    assert "wait a few minutes" in r.json()["detail"]
    assert int(r.headers["Retry-After"]) > 0
    assert store.get(sid).failures == 1  # the capped request didn't count as a try
