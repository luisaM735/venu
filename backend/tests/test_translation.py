"""Translation Service (FR-03) and its fallbacks (report §7.4)."""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app, get_photo_reader, get_translation_service
from app.sessions import store
from app.translation import Translation, TranslationError, TranslationService
from app.vision import PhotoReading

client = TestClient(app)


class FakeTranslator:
    """Knows a few translations; counts calls; can be switched off to simulate an outage."""

    TABLE = {
        "pappardelle al ragù di cinghiale": ("it", "Wide noodles with wild boar sauce"),
        "pain au fromage": ("fr", "Cheese bread"),
        "queso birria": ("es", "Cheese birria"),
    }

    def __init__(self):
        self.calls = 0
        self.down = False

    def translate(self, text, target):
        self.calls += 1
        if self.down:
            raise TranslationError("outage")
        source, translated = self.TABLE.get(text.casefold(), (target, text))
        if source == target:
            return Translation(text, source, target, text, None, "same_language", "fake")
        return Translation(text, source, target, translated, "high", "translated", "fake")


@pytest.fixture
def fake():
    return FakeTranslator()


@pytest.fixture(autouse=True)
def use_fake(fake):
    store.clear()
    service = TranslationService(fake)
    app.dependency_overrides[get_translation_service] = lambda: service
    yield service
    store.clear()
    app.dependency_overrides.pop(get_photo_reader, None)


def lookup(text, language="en"):
    return client.post(
        "/api/identify",
        json={"session_id": uuid.uuid4().hex, "input_type": "text", "text": text, "language": language},
    ).json()


# ---------- Service behavior ----------

def test_same_language_hint_skips_the_call(fake):
    t = TranslationService(fake).translate("Pad Thai", "en", source_hint="en")
    assert t.status == "same_language" and fake.calls == 0


def test_translates_and_reports_source_language_and_quality(fake):
    t = TranslationService(fake).translate("Queso birria", "en")
    assert (t.source_language, t.text, t.quality, t.status) == ("es", "Cheese birria", "high", "translated")


def test_repeat_uses_cache_without_a_new_call(fake):
    service = TranslationService(fake)
    service.translate("Queso birria", "en")
    again = service.translate("  QUESO   birria ", "en")
    assert fake.calls == 1
    assert again.status == "cached" and again.text == "Cheese birria"


def test_outage_falls_back_to_cache(fake):
    service = TranslationService(fake)
    service.translate("Queso birria", "en")
    fake.down = True
    assert service.translate("Queso birria", "en").status == "cached"


def test_outage_without_cache_passes_text_through_flagged(fake):
    fake.down = True
    t = TranslationService(fake).translate("Queso birria", "en")
    assert t.status == "unavailable"
    assert t.text == "Queso birria"  # untranslated, never invented


def test_no_api_key_means_unavailable_not_an_error():
    t = TranslationService(None).translate("Queso birria", "en")
    assert t.status == "unavailable"


def test_cache_is_per_target_language(fake):
    service = TranslationService(fake)
    service.translate("Queso birria", "en")
    service.translate("Queso birria", "fr")
    assert fake.calls == 2


def test_cache_is_bounded(fake):
    service = TranslationService(fake, cache_size=2)
    for name in ["Queso birria", "Pain au fromage", "Pappardelle al ragù di cinghiale"]:
        service.translate(name, "en")
    service.translate("Queso birria", "en")  # evicted → called again
    assert fake.calls == 4


# ---------- Through the API ----------

def test_result_shows_translation_and_credits_ai():
    body = lookup("Queso birria")
    assert body["outcome"] == "result" and body["dish_name"] == "Birria"
    assert body["translation"] == {
        "original": "Queso birria",
        "source_language": "es",
        "target_language": "en",
        "translated_text": "Cheese birria",
        "quality": "high",
        "status": "translated",
    }
    assert any(s["kind"] == "ai_model" and "translated" in s["label"] for s in body["sources"])


def test_translation_is_used_for_matching_when_it_matches_better():
    """FR-04: 'Pain au fromage' isn't in the KB, but its translation 'Cheese bread' is an alias."""
    body = lookup("Pain au fromage")
    assert body["outcome"] == "result" and body["dish_name"] == "Pão de queijo"
    assert body["confidence_breakdown"]["matched_on"] == "translation"


def test_original_wins_when_it_matches_better():
    body = lookup("Pappardelle al ragù di cinghiale")
    assert body["confidence_breakdown"]["matched_on"] == "original"


def test_outage_still_identifies_dish_and_flags_translation(fake):
    fake.down = True
    body = lookup("Queso birria")
    assert body["outcome"] == "result" and body["dish_name"] == "Birria"
    assert body["translation"]["status"] == "unavailable"
    assert body["translation"]["translated_text"] == "Queso birria"
    assert not any(s["kind"] == "ai_model" for s in body["sources"])


def test_clarify_carries_translation_too():
    body = lookup("moonlight dragon bowl")
    assert body["outcome"] == "clarify"
    assert body["translation"]["status"] == "same_language"


class Reader:
    def __init__(self, language):
        self.language = language

    def read(self, data, media_type):
        return PhotoReading(True, "Pad Thai", "clear", "printed_latin", self.language, "fake-model")


def photo_lookup(reader_language, diner_language):
    app.dependency_overrides[get_photo_reader] = lambda: Reader(reader_language)
    return client.post(
        "/api/identify-photo",
        data={"session_id": uuid.uuid4().hex, "language": diner_language},
        files={"photo": ("m.png", b"\x89PNG\r\n\x1a\n" + b"\0" * 32, "image/png")},
    ).json()


def test_photo_in_diners_language_skips_translation(fake):
    body = photo_lookup("en", "en")
    assert body["translation"]["status"] == "same_language"
    assert fake.calls == 0


def test_photo_in_other_language_is_translated(fake):
    photo_lookup("th", "en")
    assert fake.calls == 1


# ---------- response-time budget (NFR-08) ----------

class SlowTranslator:
    def __init__(self, result):
        self.result = result

    def translate(self, text, target):
        import time
        time.sleep(0.3)
        return self.result(text, target)


def test_late_translation_is_skipped_when_the_name_already_matched(monkeypatch):
    import time
    import uuid

    from fastapi.testclient import TestClient

    from app import main
    monkeypatch.setattr(main.settings, "response_budget_seconds", 0.05)
    slow = SlowTranslator(lambda text, target: Translation(text, "th", target, "Thai stir-fried noodles", "high", "translated"))
    main.app.dependency_overrides[main.get_translation_service] = lambda: TranslationService(slow)

    start = time.monotonic()
    body = TestClient(main.app).post(
        "/api/identify", json={"session_id": uuid.uuid4().hex, "input_type": "text", "text": "Pad Thai"}
    ).json()
    assert time.monotonic() - start < 0.3
    assert body["outcome"] == "result" and body["dish_name"] == "Pad Thai"
    assert body["translation"]["status"] == "unavailable"


def test_translation_needed_to_identify_is_waited_for(monkeypatch):
    import uuid

    from fastapi.testclient import TestClient

    from app import main
    monkeypatch.setattr(main.settings, "response_budget_seconds", 0.05)
    slow = SlowTranslator(lambda text, target: Translation(text, "fr", target, "Pad Thai", "high", "translated"))
    main.app.dependency_overrides[main.get_translation_service] = lambda: TranslationService(slow)

    body = TestClient(main.app).post(
        "/api/identify", json={"session_id": uuid.uuid4().hex, "input_type": "text", "text": "nouilles sautées zzq"}
    ).json()
    assert body["outcome"] == "result" and body["dish_name"] == "Pad Thai"
    assert body["confidence_breakdown"]["matched_on"] == "translation"
