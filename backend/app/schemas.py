"""Gateway contract: what the client sends and what it gets back (report §7.2).

Every response has an `outcome` field so the client knows which screen to show:
  - "result"    → confidence ≥ threshold: show the dish for the diner to review
  - "clarify"   → confidence < threshold or diner rejected: ask to retry/rephrase
  - "fallback"  → retry limit reached: suggest asking restaurant staff (FR-11)
  - "confirmed" → diner accepted the result (NFR-06 "Confirmed by you")
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ReviewStatus = Literal["likely_match", "best_guess", "confirmed_by_you"]

REVIEW_LABELS: dict[str, str] = {
    "likely_match": "Likely match — please review",
    "best_guess": "Best guess — please confirm",
    "confirmed_by_you": "Confirmed by you",
}

GENERIC_DISCLAIMER = (
    "This describes the typical version of this dish, not necessarily this "
    "restaurant's recipe. For allergies or dietary needs, ask your server."
)


# ---------- Requests ----------

class IdentifyRequest(BaseModel):
    session_id: str = Field(min_length=8, max_length=64, description="One session per dish lookup")
    input_type: Literal["text"] = Field(description="Photos use POST /api/identify-photo")
    text: str = Field(min_length=1, max_length=120)
    language: str = Field(default="en", min_length=2, max_length=8)


class FeedbackRequest(BaseModel):
    session_id: str = Field(min_length=8, max_length=64)
    result_id: str
    verdict: Literal["accept", "reject"]


# ---------- Building blocks ----------

class SourceRef(BaseModel):
    kind: Literal["knowledge_base", "image", "ai_model", "photo_reading"]
    label: str
    url: str | None = None


class DescriptionBlock(BaseModel):
    text: str
    origin: Literal["knowledge_base", "ai_generated"]  # NFR-10: sourced vs. AI text
    language: str = "en"  # the stored description is English; AI ones are in the diner's language
    reading_grade: float | None = None  # Flesch-Kincaid grade, English only (NFR-07)


class ImageInfo(BaseModel):
    """FR-07: one real photo of the dish, with what's needed to credit it (NFR-05)."""
    url: str
    provider: str  # "Wikimedia Commons"
    license: str  # e.g. "CC BY-SA 4.0"
    license_url: str | None = None
    author: str
    source_page: str  # the photo's own page, with full credit and license


class ConfidenceBreakdown(BaseModel):
    """The parts of C = 0.3R + 0.5M + 0.2G (FR-05), so a score can be audited."""
    read_quality: float  # R
    name_match: float  # M
    margin: float  # G
    matched_on: Literal["original", "translation"] = "original"


class TranslationInfo(BaseModel):
    """FR-03: what the menu name means in the diner's language, and how it was produced."""
    original: str
    source_language: str  # ISO 639-1, or "unknown"
    target_language: str
    translated_text: str
    quality: Literal["high", "medium", "low"] | None
    # translated: fresh AI translation · cached: an earlier translation reused ·
    # same_language: nothing to translate · unavailable: shown as written, flagged (§7.4)
    status: Literal["translated", "cached", "same_language", "unavailable"]


class Candidate(BaseModel):
    dish_name: str
    confidence: float
    breakdown: ConfidenceBreakdown | None = None


class PhotoReadInfo(BaseModel):
    """What Venu read from the photo, shown so the diner can check the reading."""
    text: str
    legibility: Literal["clear", "partly_legible", "illegible"]
    script: Literal["printed_latin", "printed_non_latin", "handwritten", "none"]
    language: str


# ---------- Responses ----------

class DishResult(BaseModel):
    outcome: Literal["result"] = "result"
    result_id: str
    dish_id: str
    dish_name: str
    image: ImageInfo | None
    image_status: Literal["available", "unavailable"]
    description: DescriptionBlock
    disclaimer: str = GENERIC_DISCLAIMER  # NFR-13, always a separate field
    confidence: float
    confidence_breakdown: ConfidenceBreakdown | None = None
    review_status: ReviewStatus
    review_label: str
    sources: list[SourceRef]  # NFR-05
    generated_at: datetime
    delete_after: datetime  # NFR-01
    read_from_photo: PhotoReadInfo | None = None
    translation: TranslationInfo | None = None


class ClarifyResponse(BaseModel):
    outcome: Literal["clarify"] = "clarify"
    reason: Literal["low_confidence", "no_match", "rejected", "unreadable_photo"]
    message: str
    retries_left: int
    best_guess: Candidate | None = None
    read_from_photo: PhotoReadInfo | None = None
    translation: TranslationInfo | None = None
    review_label: str = REVIEW_LABELS["best_guess"]


class FallbackResponse(BaseModel):
    outcome: Literal["fallback"] = "fallback"
    message: str


class ConfirmedResponse(BaseModel):
    outcome: Literal["confirmed"] = "confirmed"
    result_id: str
    review_status: ReviewStatus = "confirmed_by_you"
    review_label: str = REVIEW_LABELS["confirmed_by_you"]


IdentifyResponse = DishResult | ClarifyResponse | FallbackResponse
FeedbackResponse = ConfirmedResponse | ClarifyResponse | FallbackResponse
