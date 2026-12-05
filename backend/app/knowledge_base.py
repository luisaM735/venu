"""Dish Knowledge Base access and dish identification (FR-04, FR-05).

Matching is fuzzy (RapidFuzz) against each dish's canonical name and aliases.
The confidence score is the CL-03 formula in docs/architecture.md:

    C = 0.3 × R  +  0.5 × M  +  0.2 × G      (hard floor: M < 0.60 → C = 0)

  R  read quality: typed = 1.0; photo legibility clear 1.0 / partly 0.6 / illegible 0.2
  M  name match:   best similarity of the input to this dish's names, 0–1
  G  match margin: min(1, (best − second-best other dish) / 15 points)

Changes to the weights or floor need human review (report §8.4).
"""

import json
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from rapidfuzz import fuzz

DEFAULT_KB_PATH = Path(__file__).resolve().parents[2] / "data" / "dishes.json"

WEIGHT_READ = 0.3
WEIGHT_MATCH = 0.5
WEIGHT_MARGIN = 0.2
MATCH_FLOOR = 0.60
MARGIN_SCALE = 15.0  # a 15-point lead over the next dish counts as fully clear
CONTAINED_NAME_SCORE = 90.0  # input contains a dish's full name plus extra words


@dataclass(frozen=True)
class Dish:
    id: str
    name: str
    aliases: tuple[str, ...]
    cuisine: str
    description: str
    source_label: str
    source_url: str | None
    image_file: str | None = None  # pins a reviewed Commons file instead of the article's lead image


@dataclass(frozen=True)
class Match:
    dish: Dish
    confidence: float
    read_quality: float
    name_match: float
    margin: float
    runner_up: Dish | None = None


def normalize(text: str) -> str:
    """Lowercase, drop punctuation, collapse spaces. Strip accents only from Latin text,
    because removing marks from scripts like Thai or Hindi changes the word."""
    text = unicodedata.normalize("NFC", text).casefold()
    decomposed = unicodedata.normalize("NFD", text)
    stripped = "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
    if all(ord(c) < 0x0250 for c in stripped):  # Basic Latin + Latin-1 + Latin Extended
        text = stripped
    text = text.replace("&", " and ")
    # Punctuation and symbols → space. Not a [^\w] regex: that would also drop the
    # combining marks Thai and other scripts need ("ผัดไทย" → "ผ ดไทย").
    text = "".join(" " if unicodedata.category(c)[0] in "PS" else c for c in text)
    return " ".join(text.split())


def confidence_score(read_quality: float, name_match: float, margin: float) -> float:
    """The CL-03 formula, rounded to 4 places so 0.70 means exactly 0.70."""
    if name_match < MATCH_FLOOR:
        return 0.0
    c = WEIGHT_READ * read_quality + WEIGHT_MATCH * name_match + WEIGHT_MARGIN * margin
    return round(c, 4)


def name_similarity(query: str, name: str) -> float:
    """0–100 similarity between two normalized strings."""
    if not query or not name:
        return 0.0
    score = max(fuzz.ratio(query, name), fuzz.token_sort_ratio(query, name))
    # Menu text often adds words around the dish name ("Toko Tonkotsu Ramen",
    # "Arepa de queso"). If every word of the name appears in the input, treat it
    # as a strong (not perfect) match.
    name_words, query_words = set(name.split()), set(query.split())
    if len(name) >= 4 and name_words <= query_words:
        score = max(score, CONTAINED_NAME_SCORE)
    # The reverse — a vague input like "chicken" that is only part of a longer name
    # ("chicken mole") — is capped at the floor, so it can't win on match alone.
    elif query_words < name_words:
        score = min(score, MATCH_FLOOR * 100)
    return score


@lru_cache
def load_dishes(path: Path = DEFAULT_KB_PATH) -> tuple[Dish, ...]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return tuple(
        Dish(
            id=d["id"],
            name=d["name"],
            aliases=tuple(d.get("aliases", [])),
            cuisine=d["cuisine"],
            description=d["description"],
            source_label=d["source"]["label"],
            source_url=d["source"].get("url"),
            image_file=d.get("image_file"),
        )
        for d in raw["dishes"]
    )


@lru_cache
def _normalized_names(dishes: tuple[Dish, ...]) -> tuple[tuple[Dish, tuple[str, ...]], ...]:
    return tuple((d, tuple({normalize(n) for n in (d.name, *d.aliases)})) for d in dishes)


def identify(text: str, read_quality: float = 1.0, dishes: tuple[Dish, ...] | None = None) -> Match | None:
    """Best-matching dish with its confidence, or None if no dish clears the hard floor."""
    dishes = dishes if dishes is not None else load_dishes()
    query = normalize(text)
    if not query:
        return None

    scored = sorted(
        ((max(name_similarity(query, n) for n in names), dish) for dish, names in _normalized_names(dishes)),
        key=lambda pair: pair[0],
        reverse=True,
    )
    best_score, best = scored[0]
    second_score, second = scored[1] if len(scored) > 1 else (0.0, None)

    name_match = round(best_score / 100, 4)
    if name_match < MATCH_FLOOR:
        return None
    margin = round(min(1.0, (best_score - second_score) / MARGIN_SCALE), 4)
    return Match(
        dish=best,
        confidence=confidence_score(read_quality, name_match, margin),
        read_quality=read_quality,
        name_match=name_match,
        margin=margin,
        runner_up=second,
    )
