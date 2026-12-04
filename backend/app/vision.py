"""OCR Service: reads the dish name from a menu photo with Claude vision (FR-01, FR-02).

The photo is held in memory only for the length of this request. It is never
written to disk or logged (NFR-01). Only the backend calls Claude (NFR-04).
"""

import base64
import json
from dataclasses import dataclass
from typing import Literal, Protocol

import anthropic

from .config import Settings

Legibility = Literal["clear", "partly_legible", "illegible"]
Script = Literal["printed_latin", "printed_non_latin", "handwritten", "none"]

# R in the confidence formula (docs/architecture.md). Used from slice 3 on.
READ_QUALITY: dict[str, float] = {"clear": 1.0, "partly_legible": 0.6, "illegible": 0.2}

ALLOWED_MEDIA_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
MAX_PHOTO_BYTES = 3_500_000  # stays under the API's per-image limit after base64

PROMPT = """This is a photo taken by a diner of a restaurant menu, menu board, or a single dish name.

Transcribe the name of ONE dish exactly as written:
- If several dishes are visible, pick the most prominent one (largest or most centered).
- Keep the original language, spelling, and accents. Do not translate, correct, or explain.
- Transcribe only the dish name, not prices, descriptions, or section headers.
- If you can't read any dish name, set found_dish_name to false and dish_name to "".
- Never guess a dish that isn't written in the photo.

Rate legibility of the dish name:
- "clear": every letter is readable with confidence.
- "partly_legible": some letters are uncertain.
- "illegible": you can't reliably read it.

Classify the script: "printed_latin", "printed_non_latin", "handwritten", or "none" if no dish name.
Give the language of the dish name as an ISO 639-1 code (e.g. "en", "fr", "th"), or "unknown"."""

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "found_dish_name": {"type": "boolean"},
        "dish_name": {"type": "string"},
        "legibility": {"type": "string", "enum": ["clear", "partly_legible", "illegible"]},
        "script": {"type": "string", "enum": ["printed_latin", "printed_non_latin", "handwritten", "none"]},
        "language": {"type": "string"},
    },
    "required": ["found_dish_name", "dish_name", "legibility", "script", "language"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class PhotoReading:
    found: bool
    text: str
    legibility: Legibility
    script: Script
    language: str
    model: str

    @property
    def read_quality(self) -> float:
        return READ_QUALITY[self.legibility]

    @property
    def usable(self) -> bool:
        """The A2 'retake photo' short-circuit: nothing readable → don't match."""
        return self.found and bool(self.text.strip()) and self.legibility != "illegible"


class PhotoReadError(Exception):
    """The reading service failed (network, rate limit, outage, refusal)."""


class PhotoReader(Protocol):
    def read(self, image: bytes, media_type: str) -> PhotoReading: ...


def sniff_media_type(data: bytes) -> str | None:
    """Check the file's first bytes, not just its name, so a renamed file is caught."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    return None


class ClaudePhotoReader:
    def __init__(self, settings: Settings) -> None:
        if settings.anthropic_api_key is None:
            raise PhotoReadError("No API key configured")
        self._model = settings.model
        self._client = anthropic.Anthropic(
            api_key=settings.anthropic_api_key.get_secret_value(),
            timeout=30.0,  # keeps a slow call from hanging the diner (NFR-08)
            max_retries=1,
        )

    def read(self, image: bytes, media_type: str) -> PhotoReading:
        try:
            response = self._client.beta.messages.create(
                model=self._model,
                max_tokens=2048,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",  # if the model declines, a fallback model answers
                output_config={
                    "effort": "low",  # transcription is simple; keeps latency down
                    "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA},
                },
                messages=[{
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": media_type,
                                "data": base64.standard_b64encode(image).decode("ascii"),
                            },
                        },
                        {"type": "text", "text": PROMPT},
                    ],
                }],
            )
        except anthropic.RateLimitError as e:
            raise PhotoReadError("Reading service is busy") from e
        except anthropic.APIStatusError as e:
            raise PhotoReadError(f"Reading service error ({e.status_code})") from e
        except anthropic.APIConnectionError as e:
            raise PhotoReadError("Could not reach the reading service") from e

        if response.stop_reason != "end_turn":
            raise PhotoReadError(f"Reading stopped early ({response.stop_reason})")

        text = next((b.text for b in response.content if b.type == "text"), None)
        if text is None:
            raise PhotoReadError("Reading service returned no text")
        data = json.loads(text)

        return PhotoReading(
            found=data["found_dish_name"],
            text=data["dish_name"].strip(),
            legibility=data["legibility"],
            script=data["script"],
            language=data["language"],
            model=response.model,
        )
