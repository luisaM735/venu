"""Fuzzy dish matching and the confidence formula (FR-04, FR-05, CL-03)."""

import uuid

import pytest
from fastapi.testclient import TestClient

from app import knowledge_base as kb
from app.knowledge_base import MATCH_FLOOR, confidence_score, identify, normalize
from app.main import app, get_photo_reader
from app.routing import route_by_confidence
from app.sessions import store
from app.vision import PhotoReading

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh_sessions():
    store.clear()
    yield
    store.clear()
    app.dependency_overrides.clear()


# ---------- The formula ----------

def test_formula_weights():
    assert confidence_score(1.0, 1.0, 1.0) == 1.0
    assert confidence_score(0.6, 0.8, 0.5) == pytest.approx(0.3 * 0.6 + 0.5 * 0.8 + 0.2 * 0.5)


@pytest.mark.parametrize(
    "margin, expected_c, expected_route",
    [(0.45, 0.69, "clarify"), (0.50, 0.70, "result"), (0.55, 0.71, "result")],
)
def test_formula_boundaries_69_70_71(margin, expected_c, expected_route):
    """FR-05: R=1, M=0.60 puts C on the threshold, moved by G."""
    c = confidence_score(1.0, 0.60, margin)
    assert c == expected_c
    assert route_by_confidence(c, threshold=0.70) == expected_route


@pytest.mark.parametrize("name_match", [0.0, 0.3, 0.5999])
def test_hard_floor_zeroes_confidence_whatever_r_and_g(name_match):
    assert confidence_score(1.0, name_match, 1.0) == 0.0


def test_floor_is_inclusive_at_060():
    assert confidence_score(1.0, MATCH_FLOOR, 1.0) == 0.80


# ---------- Normalization ----------

@pytest.mark.parametrize(
    "raw, expected",
    [
        ("  CRÈME   Brûlée ", "creme brulee"),
        ("Shrimp & Chicken", "shrimp and chicken"),
        ("Pad-Thai!", "pad thai"),
        ("ผัดไทย", "ผัดไทย"),  # Thai marks kept: removing them changes the word
        ("Μουσακάς", "μουσακάσ"),  # Greek accents kept; casefold makes final ς → σ on both sides
    ],
)
def test_normalize(raw, expected):
    assert normalize(raw) == expected


# ---------- Matching against the real knowledge base ----------

def test_knowledge_base_has_30_to_50_plus_dishes_with_sources():
    dishes = kb.load_dishes()
    assert len(dishes) >= 30
    assert len({d.id for d in dishes}) == len(dishes)
    assert all(d.source_url and d.source_url.startswith("https://") for d in dishes)


@pytest.mark.parametrize(
    "text, dish_id",
    [
        ("pad tai", "pad-thai"),  # typo
        ("shaksuka", "shakshuka"),
        ("CREME BRULEE", "creme-brulee"),  # no accents, all caps
        ("麻婆豆腐", "mapo-tofu"),  # dish's own script
        ("김치찌개", "kimchi-jjigae"),
        ("TOKO TONKOTSU RAMEN", "tonkotsu-ramen"),  # extra menu words
        ("JOOMBALAYA SHRIMP & CHICKEN", "jambalaya"),  # misspelled on the menu itself
        ("chiken tika masala", "chicken-tikka-masala"),
    ],
)
def test_variants_reach_a_likely_match(text, dish_id):
    m = identify(text)
    assert m is not None and m.dish.id == dish_id
    assert m.confidence >= 0.70


@pytest.mark.parametrize("text", ["chicken", "noodles", "spaghetti"])
def test_vague_words_never_reach_a_likely_match(text):
    """Part of a longer name is capped at the floor, so these go to clarification."""
    m = identify(text)
    assert m is None or m.confidence < 0.70


@pytest.mark.parametrize("text", ["moonlight dragon bowl", "pizza", "rice", "!!!"])
def test_unknown_or_empty_input_has_no_match(text):
    assert identify(text) is None


def test_margin_drops_when_two_dishes_are_close():
    clear = identify("biryani")
    close = identify("chicken")  # butter chicken vs chicken adobo vs chicken mole …
    assert clear.margin == 1.0
    assert close is not None and close.margin < 0.5


# ---------- Read quality from photos lowers C (R term) ----------

class FakeReader:
    def __init__(self, text, legibility):
        self.reading = PhotoReading(
            found=True, text=text, legibility=legibility, script="printed_latin", language="en", model="fake-model"
        )

    def read(self, data, media_type):
        return self.reading


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def photo_lookup(text, legibility):
    app.dependency_overrides[get_photo_reader] = lambda: FakeReader(text, legibility)
    return client.post(
        "/api/identify-photo",
        data={"session_id": uuid.uuid4().hex},
        files={"photo": ("menu.png", PNG, "image/png")},
    ).json()


def test_clear_photo_reading_gives_full_r():
    body = photo_lookup("Shakshuka", "clear")
    assert body["outcome"] == "result"
    assert body["confidence"] == 1.0
    assert body["confidence_breakdown"] == {"read_quality": 1.0, "name_match": 1.0, "margin": 1.0, "matched_on": "original"}


def test_partly_legible_reading_lowers_confidence():
    body = photo_lookup("Shakshuka", "partly_legible")
    assert body["outcome"] == "result"
    assert body["confidence"] == pytest.approx(0.88)  # 0.3×0.6 + 0.5 + 0.2


def test_partly_legible_plus_weak_match_goes_to_clarify_with_best_guess():
    body = photo_lookup("spaghetti", "partly_legible")
    assert body["outcome"] == "clarify"
    assert body["reason"] == "low_confidence"
    assert body["best_guess"]["dish_name"] == "Spaghetti alla carbonara"
    assert body["best_guess"]["breakdown"]["read_quality"] == 0.6
    assert body["review_label"] == "Best guess — please confirm"
