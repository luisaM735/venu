"""End-to-end API paths: accept, clarify, reject, fallback (report §8.5)."""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.sessions import store

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh_sessions():
    store.clear()
    yield
    store.clear()


def new_session() -> str:
    return uuid.uuid4().hex


def lookup(session_id: str, text: str):
    return client.post(
        "/api/identify",
        json={"session_id": session_id, "input_type": "text", "text": text, "language": "en"},
    )


def send_feedback(session_id: str, result_id: str, verdict: str):
    return client.post(
        "/api/feedback",
        json={"session_id": session_id, "result_id": result_id, "verdict": verdict},
    )


# ---------- Happy path ----------

def test_known_dish_returns_reviewable_result():
    body = lookup(new_session(), "Pad Thai").json()
    assert body["outcome"] == "result"
    assert body["dish_name"] == "Pad Thai"
    # NFR-06: never "confirmed" before the diner reviews it
    assert body["review_status"] == "likely_match"
    assert body["review_label"] == "Likely match — please review"
    # NFR-05: source reference travels with the result
    assert body["sources"] and body["sources"][0]["url"].startswith("https://")
    # NFR-10 / NFR-13: origin tagged, disclaimer kept separate
    assert body["description"]["origin"] == "knowledge_base"
    assert "not necessarily this restaurant's recipe" in body["disclaimer"]
    # NFR-01: deletion time is stated
    assert body["delete_after"] > body["generated_at"]


@pytest.mark.parametrize("text", ["pad thai", "  PAD   THAI ", "phat thai"])
def test_case_spacing_and_aliases_match(text):
    assert lookup(new_session(), text).json()["dish_name"] == "Pad Thai"


def test_accept_confirms_result():
    sid = new_session()
    result = lookup(sid, "Shakshuka").json()
    body = send_feedback(sid, result["result_id"], "accept").json()
    assert body["outcome"] == "confirmed"
    assert body["review_label"] == "Confirmed by you"


# ---------- Clarification and fallback (FR-06, FR-10, FR-11) ----------

def test_unknown_dish_asks_for_clarification():
    body = lookup(new_session(), "Moonlight Dragon Bowl").json()
    assert body["outcome"] == "clarify"
    assert body["reason"] == "no_match"
    assert body["retries_left"] == 2


def test_three_failures_reach_fallback_without_inventing_a_dish():
    sid = new_session()
    assert lookup(sid, "Moonlight Dragon Bowl").json()["retries_left"] == 2
    assert lookup(sid, "Moonlite Dragon Bowl").json()["retries_left"] == 1
    body = lookup(sid, "Dragon Bowl").json()
    assert body["outcome"] == "fallback"
    assert "server" in body["message"]
    assert "dish_name" not in body


def test_retry_can_recover_after_a_miss():
    sid = new_session()
    assert lookup(sid, "moonlight dragon bowl").json()["outcome"] == "clarify"
    assert lookup(sid, "pad thai").json()["outcome"] == "result"


def test_reject_returns_to_clarification_not_dead_end():
    sid = new_session()
    result = lookup(sid, "Coq au vin").json()
    body = send_feedback(sid, result["result_id"], "reject").json()
    assert body["outcome"] == "clarify"
    assert body["reason"] == "rejected"


def test_rejects_count_toward_retry_limit():
    sid = new_session()
    for _ in range(2):
        rid = lookup(sid, "Pupusa").json()["result_id"]
        assert send_feedback(sid, rid, "reject").json()["outcome"] == "clarify"
    rid = lookup(sid, "Pupusa").json()["result_id"]
    assert send_feedback(sid, rid, "reject").json()["outcome"] == "fallback"


def test_closed_session_cannot_continue():
    sid = new_session()
    rid = lookup(sid, "Pupusa").json()["result_id"]
    send_feedback(sid, rid, "accept")
    assert lookup(sid, "Pad Thai").status_code == 409


# ---------- Input validation ----------

def test_feedback_for_unknown_result_is_rejected():
    assert send_feedback(new_session(), "not-a-real-id", "accept").status_code == 404


@pytest.mark.parametrize("text", ["", "x" * 121])
def test_invalid_text_is_rejected(text):
    assert lookup(new_session(), text).status_code == 422


def test_photo_input_not_supported_yet():
    r = client.post(
        "/api/identify",
        json={"session_id": new_session(), "input_type": "photo", "text": "x"},
    )
    assert r.status_code == 422


def test_sessions_are_independent():
    a, b = new_session(), new_session()
    lookup(a, "nope one")
    lookup(a, "nope two")
    assert lookup(b, "nope three").json()["retries_left"] == 2
