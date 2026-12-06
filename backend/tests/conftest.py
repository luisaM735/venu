"""Shared test setup: never call the real translation, description, or image providers from tests."""

import pytest

from app.descriptions import DescriptionService
from app.images import ImageService
from app.main import app, get_description_service, get_image_service, get_rate_limiter, get_translation_service
from app.ratelimit import RateLimiter
from app.translation import Translation, TranslationService


class EchoTranslator:
    """Pretends every name is already in the diner's language."""

    def translate(self, text: str, target: str) -> Translation:
        return Translation(text, target, target, text, None, "same_language")


@pytest.fixture(autouse=True)
def no_real_translation():
    service = TranslationService(EchoTranslator())
    app.dependency_overrides[get_translation_service] = lambda: service
    yield service
    app.dependency_overrides.pop(get_translation_service, None)


@pytest.fixture(autouse=True)
def no_real_images():
    """No provider: every result says "photo unavailable" unless a test installs a fake."""
    service = ImageService(None)
    app.dependency_overrides[get_image_service] = lambda: service
    yield service
    app.dependency_overrides.pop(get_image_service, None)


@pytest.fixture(autouse=True)
def no_real_descriptions():
    """No describer: every result uses the stored description unless a test installs a fake."""
    service = DescriptionService(None)
    app.dependency_overrides[get_description_service] = lambda: service
    yield service
    app.dependency_overrides.pop(get_description_service, None)


@pytest.fixture(autouse=True)
def no_rate_limit():
    """Tests send many lookups from one client; the cap has its own tests."""
    app.dependency_overrides[get_rate_limiter] = lambda: RateLimiter(0)
    yield
    app.dependency_overrides.pop(get_rate_limiter, None)
