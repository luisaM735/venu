"""FR-07 Image Retrieval Service: license rules, parsing, caching, and the provider-down path."""

import uuid

import httpx
import pytest
from fastapi.testclient import TestClient

from app.images import (
    DishImage,
    ImageError,
    ImageService,
    WikimediaImageProvider,
    article_title,
    is_free_license,
    plain_text,
)
from app.knowledge_base import Dish
from app.main import app, get_image_service

client = TestClient(app)

PAD_THAI = Dish(
    id="pad-thai", name="Pad Thai", aliases=(), cuisine="Thai", description="Noodles.",
    source_label="Wikipedia — Pad thai", source_url="https://en.wikipedia.org/wiki/Pad_thai",
)
IMAGE = DishImage(
    url="https://upload.wikimedia.org/example/960px-Phat_Thai.jpg",
    provider="Wikimedia Commons",
    license="CC BY-SA 3.0",
    license_url="https://creativecommons.org/licenses/by-sa/3.0",
    author="Takeaway",
    file_page="https://commons.wikimedia.org/wiki/File:Phat_Thai.jpg",
)


def wiki_api(lead="Phat_Thai.jpg", repo="shared", license_name="CC BY-SA 3.0", non_free=None, status=200, seen=None):
    """A fake Wikipedia API: answers the lead-image query and the file-info query."""

    def handler(request: httpx.Request) -> httpx.Response:
        params = dict(request.url.params)
        if seen is not None:
            seen.append(params)
        if status != 200:
            return httpx.Response(status)
        if params.get("prop") == "pageimages":
            page = {"title": params["titles"]}
            if lead:
                page["pageimage"] = lead
            return httpx.Response(200, json={"query": {"pages": [page]}})
        meta = {
            "LicenseShortName": {"value": license_name},
            "LicenseUrl": {"value": "https://creativecommons.org/licenses/by-sa/3.0"},
            "Artist": {"value": '<a href="//commons.wikimedia.org/wiki/User:Takeaway">Takeaway</a> &amp; friends'},
        }
        if non_free is not None:
            meta["NonFree"] = {"value": non_free}
        return httpx.Response(200, json={"query": {"pages": [{
            "title": params["titles"],
            "missing": True,  # what Wikipedia really says for a Commons-hosted file
            "known": True,
            "imagerepository": repo,
            "imageinfo": [{
                "url": "https://upload.wikimedia.org/full.jpg",
                "thumburl": "https://upload.wikimedia.org/960px.jpg",
                "descriptionurl": "https://commons.wikimedia.org/wiki/" + params["titles"],
                "extmetadata": meta,
            }],
        }]}})

    return WikimediaImageProvider("test-agent", client=httpx.Client(transport=httpx.MockTransport(handler)))


# ---------- helpers ----------

@pytest.mark.parametrize(
    ("url", "title"),
    [
        ("https://en.wikipedia.org/wiki/Pad_thai", "Pad_thai"),
        ("https://en.wikipedia.org/wiki/P%C3%A3o_de_queijo", "Pão_de_queijo"),
        ("https://example.com/wiki/Pad_thai", None),
        (None, None),
    ],
)
def test_article_title(url, title):
    assert article_title(url) == title


@pytest.mark.parametrize(
    ("name", "free"),
    [
        ("CC BY-SA 4.0", True),
        ("CC BY 2.0", True),
        ("CC0", True),
        ("Public domain", True),
        ("PD", True),
        ("CC BY-NC 2.0", False),  # non-commercial: not allowed
        ("CC BY-ND 4.0", False),  # no derivatives: not allowed
        ("CC BY-NC-SA 3.0", False),
        ("Fair use", False),
        ("", False),
    ],
)
def test_license_rules(name, free):
    assert is_free_license(name) is free


def test_author_html_becomes_plain_text():
    assert plain_text('<a href="x">Jane</a> &amp; <span>Sam</span>') == "Jane & Sam"


# ---------- Wikimedia provider ----------

def test_finds_lead_image_with_credit():
    image = wiki_api().find(PAD_THAI)
    assert image.url == "https://upload.wikimedia.org/960px.jpg"
    assert image.provider == "Wikimedia Commons"
    assert image.license == "CC BY-SA 3.0"
    assert image.author == "Takeaway & friends"
    assert image.file_page == "https://commons.wikimedia.org/wiki/File:Phat_Thai.jpg"


def test_pinned_file_skips_lead_image_lookup():
    seen = []
    pinned = Dish(**{**PAD_THAI.__dict__, "image_file": "File:Reviewed.jpg"})
    image = wiki_api(seen=seen).find(pinned)
    assert image.file_page.endswith("File:Reviewed.jpg")
    assert [p["prop"] for p in seen] == ["imageinfo"]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"repo": "local"},  # Wikipedia-only upload, may be fair use
        {"non_free": "true"},
        {"license_name": "CC BY-NC 2.0"},
        {"lead": None},  # article has no free lead image
    ],
)
def test_no_photo_unless_freely_licensed(kwargs):
    assert wiki_api(**kwargs).find(PAD_THAI) is None


def test_dish_without_wikipedia_link_has_no_photo():
    no_link = Dish(**{**PAD_THAI.__dict__, "source_url": None})
    assert wiki_api().find(no_link) is None


def test_provider_error_raises_image_error():
    with pytest.raises(ImageError):
        wiki_api(status=503).find(PAD_THAI)


def test_sends_only_the_article_title():
    seen = []
    wiki_api(seen=seen).find(PAD_THAI)
    assert seen[0]["titles"] == "Pad_thai"
    assert seen[0]["pilicense"] == "free"


# ---------- service: cache and degradation ----------

class CountingProvider:
    def __init__(self, result=IMAGE, fail=False):
        self.calls, self.result, self.fail = 0, result, fail

    def find(self, dish):
        self.calls += 1
        if self.fail:
            raise ImageError("down")
        return self.result


def test_cache_avoids_second_call():
    provider = CountingProvider()
    service = ImageService(provider)
    assert service.lookup(PAD_THAI).status == "available"
    assert service.lookup(PAD_THAI).image == IMAGE
    assert provider.calls == 1


def test_no_photo_is_cached_too():
    provider = CountingProvider(result=None)
    service = ImageService(provider)
    service.lookup(PAD_THAI)
    assert service.lookup(PAD_THAI).status == "unavailable"
    assert provider.calls == 1


def test_provider_down_is_unavailable_and_retried_later():
    provider = CountingProvider(fail=True)
    service = ImageService(provider)
    assert service.lookup(PAD_THAI).status == "unavailable"
    provider.fail = False
    assert service.lookup(PAD_THAI).status == "available"
    assert provider.calls == 2


# ---------- through the API ----------

def lookup(text):
    return client.post(
        "/api/identify", json={"session_id": uuid.uuid4().hex, "input_type": "text", "text": text}
    ).json()


def test_result_carries_photo_and_its_source():
    app.dependency_overrides[get_image_service] = lambda: ImageService(CountingProvider())
    body = lookup("Pad Thai")
    assert body["outcome"] == "result"
    assert body["image_status"] == "available"
    assert body["image"]["license"] == "CC BY-SA 3.0"
    assert body["image"]["author"] == "Takeaway"
    image_sources = [s for s in body["sources"] if s["kind"] == "image"]
    assert image_sources == [{
        "kind": "image",
        "label": "Photo: Takeaway, CC BY-SA 3.0, via Wikimedia Commons",
        "url": "https://commons.wikimedia.org/wiki/File:Phat_Thai.jpg",
    }]


def test_provider_down_still_returns_the_dish():
    app.dependency_overrides[get_image_service] = lambda: ImageService(CountingProvider(fail=True))
    body = lookup("Pad Thai")
    assert body["outcome"] == "result"
    assert body["image"] is None
    assert body["image_status"] == "unavailable"
    assert body["description"]["text"]
    assert not [s for s in body["sources"] if s["kind"] == "image"]


def test_no_image_lookup_below_threshold():
    provider = CountingProvider()
    app.dependency_overrides[get_image_service] = lambda: ImageService(provider)
    assert lookup("chicken")["outcome"] == "clarify"
    assert provider.calls == 0
