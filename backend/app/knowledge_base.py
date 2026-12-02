"""Dish Knowledge Base access and dish identification.

SLICE 1 STUB: matching is exact (case-insensitive) on canonical names and
aliases, giving confidence 1.0 or no match. Slice 3 replaces this with fuzzy
matching and the weighted confidence formula (docs/architecture.md).
"""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DEFAULT_KB_PATH = Path(__file__).resolve().parents[2] / "data" / "dishes.json"


@dataclass(frozen=True)
class Dish:
    id: str
    name: str
    aliases: tuple[str, ...]
    cuisine: str
    description: str
    source_label: str
    source_url: str | None


@dataclass(frozen=True)
class Match:
    dish: Dish
    confidence: float


def _normalize(text: str) -> str:
    return " ".join(text.casefold().split())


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
        )
        for d in raw["dishes"]
    )


def identify(text: str, dishes: tuple[Dish, ...] | None = None) -> Match | None:
    dishes = dishes if dishes is not None else load_dishes()
    query = _normalize(text)
    for dish in dishes:
        if query == _normalize(dish.name) or query in {_normalize(a) for a in dish.aliases}:
            return Match(dish=dish, confidence=1.0)
    return None
