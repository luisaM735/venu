"""Shared test setup: never call the real translation API from tests."""

import pytest

from app.main import app, get_translation_service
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
