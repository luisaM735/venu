"""Photo input path (FR-01, FR-02, A2 §7.4 exceptions). Uses a fake reader: no API calls."""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app, get_photo_reader
from app.sessions import store
from app.vision import PhotoReading, PhotoReadError, sniff_media_type

client = TestClient(app)

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 200  # smallest bytes that look like a JPEG
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 200


def reading(text="Shakshuka", legibility="clear", found=True, script="printed_latin", language="en"):
    return PhotoReading(found=found, text=text, legibility=legibility, script=script, language=language, model="fake-model")


class FakeReader:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.calls = result, error, 0

    def read(self, image, media_type):
        self.calls += 1
        if self.error:
            raise self.error
        return self.result


@pytest.fixture(autouse=True)
def clean():
    store.clear()
    yield
    store.clear()
    app.dependency_overrides.clear()


def use_reader(reader):
    app.dependency_overrides[get_photo_reader] = lambda: reader
    return reader


def upload(session_id, data=JPEG, filename="menu.jpg", content_type="image/jpeg"):
    return client.post(
        "/api/identify-photo",
        data={"session_id": session_id, "language": "en"},
        files={"photo": (filename, data, content_type)},
    )


def sid():
    return uuid.uuid4().hex


# ---------- Happy path ----------

def test_clear_photo_of_known_dish_returns_result_with_reading():
    use_reader(FakeReader(reading("Shakshuka")))
    body = upload(sid()).json()
    assert body["outcome"] == "result"
    assert body["dish_name"] == "Shakshuka"
    assert body["review_status"] == "likely_match"
    assert body["read_from_photo"]["text"] == "Shakshuka"
    assert body["read_from_photo"]["legibility"] == "clear"
    # NFR-05: the reading step is listed as a source
    assert body["sources"][0]["kind"] == "photo_reading"
    assert "fake-model" in body["sources"][0]["label"]


def test_foreign_language_name_matches_original_spelling():
    use_reader(FakeReader(reading("Coq au vin", language="fr")))
    body = upload(sid()).json()
    assert body["dish_name"] == "Coq au vin"
    assert body["read_from_photo"]["language"] == "fr"


def test_png_is_accepted():
    use_reader(FakeReader(reading("Pupusa")))
    assert upload(sid(), PNG, "menu.png", "image/png").json()["outcome"] == "result"


# ---------- Unreadable photos (A2 "retake photo" short-circuit) ----------

@pytest.mark.parametrize(
    "r",
    [
        reading("", found=False, legibility="illegible", script="none"),
        reading("Sh??k", legibility="illegible"),
        reading("   ", found=True),
    ],
)
def test_unreadable_photo_asks_to_retake_and_counts_as_a_try(r):
    use_reader(FakeReader(r))
    body = upload(sid()).json()
    assert body["outcome"] == "clarify"
    assert body["reason"] == "unreadable_photo"
    assert body["retries_left"] == 2


def test_readable_but_unknown_dish_shows_what_was_read():
    use_reader(FakeReader(reading("Moonlight Dragon Bowl")))
    body = upload(sid()).json()
    assert body["reason"] == "no_match"
    assert body["read_from_photo"]["text"] == "Moonlight Dragon Bowl"


def test_three_unreadable_photos_reach_fallback():
    use_reader(FakeReader(reading("", found=False, legibility="illegible", script="none")))
    s = sid()
    upload(s)
    upload(s)
    assert upload(s).json()["outcome"] == "fallback"


def test_photo_then_typed_retry_shares_the_retry_count():
    use_reader(FakeReader(reading("", found=False, legibility="illegible", script="none")))
    s = sid()
    upload(s)
    body = client.post("/api/identify", json={"session_id": s, "input_type": "text", "text": "pupusa"}).json()
    assert body["outcome"] == "result"  # FR-06: recover by typing, no restart


# ---------- Bad uploads are rejected before any AI call ----------

@pytest.mark.parametrize(
    "data, status",
    [
        (b"", 400),
        (b"%PDF-1.7 not an image", 415),
        (b"just some text", 415),
    ],
)
def test_bad_upload_rejected_without_calling_reader(data, status):
    reader = use_reader(FakeReader(reading()))
    r = upload(sid(), data, "menu.jpg", "image/jpeg")
    assert r.status_code == status
    assert reader.calls == 0


def test_too_large_photo_rejected(monkeypatch):
    import app.main as main
    monkeypatch.setattr(main, "MAX_PHOTO_BYTES", 100)
    reader = use_reader(FakeReader(reading()))
    assert upload(sid()).status_code == 413
    assert reader.calls == 0


def test_bad_upload_does_not_use_a_retry():
    use_reader(FakeReader(reading("Moonlight Dragon Bowl")))
    s = sid()
    upload(s, b"not an image")
    assert upload(s).json()["retries_left"] == 2


# ---------- Service failures (A2 §7.4) ----------

def test_reading_service_down_returns_503_and_keeps_retries():
    use_reader(FakeReader(error=PhotoReadError("outage")))
    s = sid()
    r = upload(s)
    assert r.status_code == 503
    assert "Type the dish name" in r.json()["detail"]
    use_reader(FakeReader(reading("Moonlight Dragon Bowl")))
    assert upload(s).json()["retries_left"] == 2


def test_no_api_key_gives_friendly_503(monkeypatch):
    import app.main as main
    monkeypatch.setattr(main.settings, "anthropic_api_key", None)
    r = upload(sid())
    assert r.status_code == 503
    assert "Type the dish name" in r.json()["detail"]


# ---------- File-type sniffing ----------

@pytest.mark.parametrize(
    "data, expected",
    [
        (JPEG, "image/jpeg"),
        (PNG, "image/png"),
        (b"RIFF\x00\x00\x00\x00WEBPVP8 ", "image/webp"),
        (b"GIF89a....", "image/gif"),
        (b"%PDF-1.7", None),
    ],
)
def test_sniff_media_type(data, expected):
    assert sniff_media_type(data) == expected
