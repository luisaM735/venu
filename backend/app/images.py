"""Image Retrieval Service: one real photo of the identified dish, with its license (FR-07;
report §7.3, §7.4).

Source: Wikimedia Commons, reached through the Wikipedia article each dish already links
to in the Dish Knowledge Base. The article's lead image is used unless the dish pins a
specific file (`"image_file"` in data/dishes.json) after human review.

License rules — a photo is only shown if all hold:
  - the file lives on Wikimedia Commons (not a Wikipedia-only "fair use" upload),
  - Commons does not mark it non-free,
  - its license is public domain, CC0, CC BY, or CC BY-SA.
The author, license, and file page travel with the image so it can be credited (NFR-05).

Provider slow or down → no photo, status "unavailable"; the result is still shown.
No key is needed. Requests carry only the dish's article title — nothing about the diner.
"""

import html
import re
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Literal, Protocol
from urllib.parse import unquote, urlparse

import httpx

from .knowledge_base import Dish

API_URL = "https://en.wikipedia.org/w/api.php"
PROVIDER = "Wikimedia Commons"
# "CC BY-SA 4.0" yes; "CC BY-NC 2.0" or "CC BY-ND" no (the name must end or hit a space right after BY / BY-SA).
FREE_LICENSE = re.compile(r"^(public domain|pd|cc0|cc by(-sa)?)(\s|$)", re.IGNORECASE)

ImageStatus = Literal["available", "unavailable"]


@dataclass(frozen=True)
class DishImage:
    url: str  # a ~960 px wide copy, served by Wikimedia
    provider: str
    license: str  # e.g. "CC BY-SA 4.0"
    license_url: str | None
    author: str  # plain text, from the file's metadata
    file_page: str  # Commons page with the full credit and license


class ImageError(Exception):
    """The image provider failed (network, timeout, bad response)."""


class ImageProvider(Protocol):
    def find(self, dish: Dish) -> DishImage | None:
        """A licensed photo for the dish, None if there isn't one; ImageError if the provider fails."""
        ...


def article_title(url: str | None) -> str | None:
    """'https://en.wikipedia.org/wiki/Pad_thai' → 'Pad_thai'."""
    if not url:
        return None
    parts = urlparse(url)
    if not parts.netloc.endswith("wikipedia.org") or not parts.path.startswith("/wiki/"):
        return None
    return unquote(parts.path.removeprefix("/wiki/")) or None


def plain_text(value: str) -> str:
    """Commons author fields are HTML (links, spans); keep only the readable text."""
    text = re.sub(r"<[^>]+>", " ", value or "")
    return " ".join(html.unescape(text).split())


def is_free_license(license_name: str) -> bool:
    return bool(FREE_LICENSE.match(license_name.strip()))


class WikimediaImageProvider:
    def __init__(self, user_agent: str, timeout: float = 2.0, client: httpx.Client | None = None) -> None:
        # Wikimedia blocks requests that don't name the app and a contact (its User-Agent policy).
        self._client = client or httpx.Client(headers={"User-Agent": user_agent}, timeout=timeout)

    def _query(self, **params) -> dict:
        try:
            r = self._client.get(API_URL, params={"action": "query", "format": "json", "formatversion": 2, **params})
            r.raise_for_status()
            return r.json()
        except (httpx.HTTPError, ValueError) as e:
            raise ImageError(f"Image provider error: {e.__class__.__name__}") from e

    def _lead_image(self, title: str) -> str | None:
        data = self._query(titles=title, redirects=1, prop="pageimages", piprop="name", pilicense="free")
        pages = data.get("query", {}).get("pages", [])
        return pages[0].get("pageimage") if pages else None

    def find(self, dish: Dish) -> DishImage | None:
        file_name = dish.image_file
        if not file_name:
            title = article_title(dish.source_url)
            if not title:
                return None
            file_name = self._lead_image(title)
            if not file_name:
                return None
        file_name = file_name.removeprefix("File:")

        data = self._query(
            titles=f"File:{file_name}",
            prop="imageinfo",
            iiprop="url|extmetadata",
            iiurlwidth=960,
            iiextmetadatafilter="LicenseShortName|LicenseUrl|Artist|NonFree",
        )
        pages = data.get("query", {}).get("pages", [])
        # Commons files show up on Wikipedia as "missing" (not uploaded locally) but still
        # have imageinfo, so only a missing imageinfo means there's no file.
        if not pages or not pages[0].get("imageinfo"):
            return None
        page, info = pages[0], pages[0]["imageinfo"][0]
        meta = {k: v.get("value", "") for k, v in info.get("extmetadata", {}).items()}

        if page.get("imagerepository") != "shared":  # not on Commons → may be a fair-use upload
            return None
        if str(meta.get("NonFree", "")).lower() in ("true", "1"):
            return None
        license_name = plain_text(meta.get("LicenseShortName", ""))
        if not is_free_license(license_name):
            return None

        return DishImage(
            url=info.get("thumburl") or info["url"],
            provider=PROVIDER,
            license=license_name,
            license_url=meta.get("LicenseUrl") or None,
            author=plain_text(meta.get("Artist", "")) or "Unknown author",
            file_page=info.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/File:{file_name}",
        )


@dataclass(frozen=True)
class ImageLookup:
    image: DishImage | None
    status: ImageStatus
    seconds: float = 0.0


class ImageService:
    """Caches per dish so repeat lookups are instant; never lets a provider failure break a result."""

    def __init__(self, provider: ImageProvider | None, cache_size: int = 500) -> None:
        self._provider = provider
        self._cache: OrderedDict[str, DishImage | None] = OrderedDict()
        self._cache_size = cache_size
        self._lock = threading.Lock()

    def lookup(self, dish: Dish) -> ImageLookup:
        with self._lock:
            if dish.id in self._cache:
                self._cache.move_to_end(dish.id)
                image = self._cache[dish.id]
                return ImageLookup(image, "available" if image else "unavailable")

        if self._provider is None:
            return ImageLookup(None, "unavailable")
        start = time.perf_counter()
        try:
            image = self._provider.find(dish)
        except ImageError:
            # Not cached: the provider may be back next time.
            return ImageLookup(None, "unavailable", time.perf_counter() - start)
        elapsed = time.perf_counter() - start

        with self._lock:  # "no licensed photo" is cached too, so we don't ask again each time
            self._cache[dish.id] = image
            while len(self._cache) > self._cache_size:
                self._cache.popitem(last=False)
        return ImageLookup(image, "available" if image else "unavailable", elapsed)

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()
