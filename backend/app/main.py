"""API Gateway — the only entry point the client talks to (NFR-03, NFR-04)."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from . import __version__
from .config import get_settings
from .images import ImageService, WikimediaImageProvider
from .knowledge_base import identify
from .routing import after_failure, route_by_confidence
from .schemas import (
    REVIEW_LABELS,
    Candidate,
    ClarifyResponse,
    ConfidenceBreakdown,
    ConfirmedResponse,
    DescriptionBlock,
    DishResult,
    FallbackResponse,
    FeedbackRequest,
    FeedbackResponse,
    ImageInfo,
    IdentifyRequest,
    IdentifyResponse,
    PhotoReadInfo,
    SourceRef,
    TranslationInfo,
)
from .sessions import SessionState, store
from .translation import ClaudeTranslator, Translation, TranslationError, TranslationService
from .vision import (
    ALLOWED_MEDIA_TYPES,
    MAX_PHOTO_BYTES,
    ClaudePhotoReader,
    PhotoReader,
    PhotoReadError,
    PhotoReading,
    sniff_media_type,
)

settings = get_settings()

app = FastAPI(
    title="Venu API",
    version=__version__,
    description="Identify unfamiliar menu dishes with a confidence-gated, source-traceable result.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.allowed_origin],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

FALLBACK_MESSAGE = (
    "Venu couldn't identify this dish with confidence. "
    "Your server can tell you exactly what's in it."
)

CLARIFY_MESSAGES = {
    "no_match": "Venu didn't recognize that dish name. Check the spelling, or try the name exactly as it appears on the menu.",
    "low_confidence": "Venu isn't sure about this one. Check the best guess below, or try typing the name again.",
    "rejected": "Thanks for checking. Try typing the name again, maybe with a different spelling.",
    "unreadable_photo": "Venu couldn't read a dish name in that photo. Try a closer, steadier photo in good light, or type the name.",
}


def get_photo_reader() -> PhotoReader:
    """Dependency so tests can swap in a fake reader without calling the API."""
    try:
        return ClaudePhotoReader(settings)
    except PhotoReadError as e:
        raise HTTPException(status_code=503, detail="Photo reading isn't set up. Type the dish name instead.") from e


_translation_service: TranslationService | None = None


def get_translation_service() -> TranslationService:
    """One shared service so its cache (the offline fallback) lasts across requests.
    Without a key it still works: every translation comes back "unavailable"."""
    global _translation_service
    if _translation_service is None:
        try:
            translator = ClaudeTranslator(settings)
        except TranslationError:
            translator = None
        _translation_service = TranslationService(translator)
    return _translation_service


def _translation_info(t: Translation | None) -> TranslationInfo | None:
    if t is None:
        return None
    return TranslationInfo(
        original=t.original,
        source_language=t.source_language,
        target_language=t.target_language,
        translated_text=t.text,
        quality=t.quality,
        status=t.status,
    )


_image_service: ImageService | None = None


def get_image_service() -> ImageService:
    """One shared service so its per-dish cache lasts across requests."""
    global _image_service
    if _image_service is None:
        provider = WikimediaImageProvider(settings.image_user_agent, timeout=settings.image_timeout_seconds)
        _image_service = ImageService(provider)
    return _image_service


@app.get("/api/health")
def health() -> dict:
    """Liveness check. Reports whether an AI key is configured, never the key itself."""
    return {
        "status": "ok",
        "version": __version__,
        "ai_configured": settings.anthropic_api_key is not None,
    }


def _handle_failure(
    session: SessionState,
    reason: str,
    best_guess: Candidate | None = None,
    read_info: PhotoReadInfo | None = None,
    translation: TranslationInfo | None = None,
) -> ClarifyResponse | FallbackResponse:
    session.failures += 1
    step, retries_left = after_failure(session.failures)
    if step == "fallback":
        session.closed = True
        return FallbackResponse(message=FALLBACK_MESSAGE)
    return ClarifyResponse(
        reason=reason,
        message=CLARIFY_MESSAGES[reason],
        retries_left=retries_left,
        best_guess=best_guess,
        read_from_photo=read_info,
        translation=translation,
    )


def _open_session(session_id: str) -> SessionState:
    session = store.get(session_id)
    if session.closed:
        raise HTTPException(status_code=409, detail="This lookup has ended. Start a new one.")
    return session


def _match_and_route(
    session: SessionState,
    text: str,
    reading: PhotoReading | None = None,
    translation: Translation | None = None,
    images: ImageService | None = None,
) -> IdentifyResponse:
    """Shared by typed and photo input: match → confidence gate → compose result."""
    read_info = (
        PhotoReadInfo(text=reading.text, legibility=reading.legibility, script=reading.script, language=reading.language)
        if reading
        else None
    )

    read_quality = reading.read_quality if reading else 1.0  # R: typed text is read perfectly
    tr_info = _translation_info(translation)

    # FR-04: match the name as written, and its translation if there is one; keep the better.
    match, matched_on = identify(text, read_quality=read_quality), "original"
    if translation and translation.translated and translation.text.casefold() != text.casefold():
        alt = identify(translation.text, read_quality=read_quality)
        if alt and (match is None or alt.confidence > match.confidence):
            match, matched_on = alt, "translation"
    if match is None:
        return _handle_failure(session, "no_match", read_info=read_info, translation=tr_info)

    breakdown = ConfidenceBreakdown(
        read_quality=match.read_quality, name_match=match.name_match, margin=match.margin, matched_on=matched_on
    )
    if route_by_confidence(match.confidence, settings.confidence_threshold) == "clarify":
        guess = Candidate(dish_name=match.dish.name, confidence=match.confidence, breakdown=breakdown)
        return _handle_failure(session, "low_confidence", best_guess=guess, read_info=read_info, translation=tr_info)

    now = datetime.now(timezone.utc)
    result_id = uuid.uuid4().hex
    session.result_ids.add(result_id)
    dish = match.dish

    # FR-07: only for results that cleared the threshold (A2 §7.3); a provider problem
    # gives "photo unavailable" instead of an error (§7.4).
    lookup = images.lookup(dish) if images else None
    image = None
    sources = [SourceRef(kind="knowledge_base", label=dish.source_label, url=dish.source_url)]
    if lookup and lookup.image:
        img = lookup.image
        image = ImageInfo(
            url=img.url,
            provider=img.provider,
            license=img.license,
            license_url=img.license_url,
            author=img.author,
            source_page=img.file_page,
        )
        sources.append(SourceRef(kind="image", label=f"Photo: {img.author}, {img.license}, via {img.provider}", url=img.file_page))
    if translation and translation.translated:
        sources.insert(0, SourceRef(kind="ai_model", label="Menu name translated by AI (Claude)"))
    if reading:
        sources.insert(0, SourceRef(kind="photo_reading", label=f"Dish name read from your photo by {reading.model}"))

    return DishResult(
        result_id=result_id,
        dish_id=dish.id,
        dish_name=dish.name,
        image=image,
        image_status="available" if image else "unavailable",
        description=DescriptionBlock(text=dish.description, origin="knowledge_base"),
        confidence=match.confidence,
        confidence_breakdown=breakdown,
        review_status="likely_match",
        review_label=REVIEW_LABELS["likely_match"],
        sources=sources,
        generated_at=now,
        delete_after=now + timedelta(hours=settings.retention_hours),
        read_from_photo=read_info,
        translation=tr_info,
    )


@app.post("/api/identify", response_model=IdentifyResponse)
def identify_dish(
    req: IdentifyRequest,
    translator: Annotated[TranslationService, Depends(get_translation_service)],
    images: Annotated[ImageService, Depends(get_image_service)],
) -> IdentifyResponse:
    session = _open_session(req.session_id)
    translation = translator.translate(req.text, req.language)
    return _match_and_route(session, req.text, translation=translation, images=images)


@app.post("/api/identify-photo", response_model=IdentifyResponse)
def identify_photo(
    session_id: Annotated[str, Form(min_length=8, max_length=64)],
    photo: Annotated[UploadFile, File()],
    reader: Annotated[PhotoReader, Depends(get_photo_reader)],
    translator: Annotated[TranslationService, Depends(get_translation_service)],
    images: Annotated[ImageService, Depends(get_image_service)],
    language: Annotated[str, Form(min_length=2, max_length=8)] = "en",
) -> IdentifyResponse:
    session = _open_session(session_id)

    # Validate before any AI call (A2 §7.4: bad upload → re-prompt, no partial request)
    data = photo.file.read(MAX_PHOTO_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="The photo was empty. Please take it again.")
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(status_code=413, detail="That photo is too large. Please try a smaller one.")
    media_type = sniff_media_type(data)
    if media_type not in ALLOWED_MEDIA_TYPES:
        raise HTTPException(status_code=415, detail="That file doesn't look like a photo. Use JPEG, PNG, WebP, or GIF.")

    try:
        reading = reader.read(data, media_type)
    except PhotoReadError as e:
        # A service problem isn't the diner's fault, so it doesn't use up a retry.
        raise HTTPException(status_code=503, detail="Venu couldn't read the photo right now. Type the dish name instead.") from e
    finally:
        del data  # photo leaves memory with the request (NFR-01)

    if not reading.usable:
        read_info = PhotoReadInfo(
            text=reading.text, legibility=reading.legibility, script=reading.script, language=reading.language
        )
        return _handle_failure(session, "unreadable_photo", read_info=read_info)

    translation = translator.translate(reading.text, language, source_hint=reading.language)
    return _match_and_route(session, reading.text, reading, translation, images)


@app.post("/api/feedback", response_model=FeedbackResponse)
def feedback(req: FeedbackRequest) -> FeedbackResponse:
    session = _open_session(req.session_id)
    if req.result_id not in session.result_ids:
        raise HTTPException(status_code=404, detail="Unknown result for this session.")

    if req.verdict == "accept":
        session.closed = True
        return ConfirmedResponse(result_id=req.result_id)
    return _handle_failure(session, "rejected")
