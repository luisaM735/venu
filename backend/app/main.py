"""API Gateway — the only entry point the client talks to (NFR-03, NFR-04)."""

import time
import uuid
from contextlib import asynccontextmanager
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import __version__
from .config import get_settings
from .descriptions import ClaudeDescriber, DescriptionError, DescriptionService, reading_grade, stored_description
from .images import ImageService, WikimediaImageProvider
from .knowledge_base import Dish, identify
from .ratelimit import RateLimiter
from .retention import RetentionJob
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

@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Warm up, then start the retention job with the server; stop it on shutdown (NFR-01).

    Warm-up builds the shared services and loads the syllable dictionary once, before the server
    takes requests, so the first diner doesn't wait for it (it took 10+ s on the hosting CPU)."""
    get_translation_service()
    get_image_service()
    get_description_service()
    reading_grade("Warm up the syllable dictionary.", "en")
    job = get_retention_job()
    job.start()
    yield
    job.stop()


app = FastAPI(
    title="Venu API",
    version=__version__,
    description="Identify unfamiliar menu dishes with a confidence-gated, source-traceable result.",
    lifespan=lifespan,
)

@app.middleware("http")
async def security_headers(request: Request, call_next):
    """NFR-03: once served over HTTPS, browsers are told to keep using HTTPS (HSTS). Also: no
    MIME sniffing, and no referrer sent to other sites (e.g. Wikimedia when loading photos)."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.scheme == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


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


_description_service: DescriptionService | None = None


def get_description_service() -> DescriptionService:
    """One shared service so its cache lasts. Without a key, every result uses the stored description."""
    global _description_service
    if _description_service is None:
        try:
            describer = ClaudeDescriber(settings)
        except DescriptionError:
            describer = None
        _description_service = DescriptionService(describer)
    return _description_service


# Photo lookup and description run side by side, and alongside the translation, so the
# slowest one sets the wait instead of their sum (NFR-08).
_workers = ThreadPoolExecutor(max_workers=16, thread_name_prefix="venu-compose")


@dataclass
class _ComposeJobs:
    """Photo and description work already started for one dish."""
    dish_id: str
    image: Future | None
    description: Future | None


def _start_compose(dish: Dish, images, descriptions, language: str) -> _ComposeJobs:
    return _ComposeJobs(
        dish_id=dish.id,
        image=_workers.submit(images.lookup, dish) if images else None,
        description=_workers.submit(descriptions.describe, dish, language) if descriptions else None,
    )


def _prefetch(text: str, read_quality: float, images, descriptions, language: str) -> _ComposeJobs | None:
    """If the name as written already clears the threshold, start the photo and description
    now, while the translation runs. Nothing starts for a below-threshold match (A2 §7.3)."""
    match = identify(text, read_quality=read_quality)
    if match and route_by_confidence(match.confidence, settings.confidence_threshold) == "result":
        return _start_compose(match.dish, images, descriptions, language)
    return None


def _deadline() -> float:
    """Optional parts (translation, photo, AI description) must be ready by this time (NFR-08)."""
    return time.monotonic() + settings.response_budget_seconds


def _wait(job: Future | None, deadline: float, default):
    """Wait until the deadline; past it, use the fallback. A late job keeps running and fills
    its service's cache, so the next lookup of this dish is instant."""
    if job is None:
        return default
    try:
        return job.result(timeout=max(0.0, deadline - time.monotonic()))
    except FutureTimeout:
        return default


def _translate_within_budget(translator, text, language, deadline, prefetched, source_hint=None) -> Translation:
    """If the name as written already matched a dish, the translation is only shown, not needed
    to identify it, so it gets the same deadline; late → shown untranslated, like an outage
    (A2 §7.4). Otherwise matching depends on it, so wait for it."""
    if prefetched is None:
        return translator.translate(text, language, source_hint=source_hint)
    job = _workers.submit(translator.translate, text, language, source_hint)
    late = Translation(text, (source_hint or "unknown"), language, text, None, "unavailable")
    return _wait(job, deadline, late)


_rate_limiter = RateLimiter(settings.rate_limit_per_10_min)


def get_rate_limiter() -> RateLimiter:
    return _rate_limiter


def enforce_rate_limit(request: Request, limiter: Annotated[RateLimiter, Depends(get_rate_limiter)]) -> None:
    """Runs before any AI call or session change, so a capped lookup costs nothing and uses no retry."""
    key = request.client.host if request.client else "unknown"
    if not limiter.allow(key):
        raise HTTPException(
            status_code=429,
            detail="You've looked up a lot of dishes in a short time. Please wait a few minutes and try again.",
            headers={"Retry-After": str(limiter.retry_after(key))},
        )


_retention_job: RetentionJob | None = None


def get_retention_job() -> RetentionJob:
    global _retention_job
    if _retention_job is None:
        _retention_job = RetentionJob(
            {"sessions": store, "translation_cache": get_translation_service()},
            retention_hours=settings.retention_hours,
            interval_seconds=settings.retention_check_minutes * 60,
        )
    return _retention_job


@app.get("/api/health")
def health() -> dict:
    """Liveness check. Reports whether an AI key is configured (never the key itself) and when
    the retention job last ran (times and counts only, no content)."""
    return {
        "status": "ok",
        "version": __version__,
        "ai_configured": settings.anthropic_api_key is not None,
        "retention": get_retention_job().status(),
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
    descriptions: DescriptionService | None = None,
    language: str = "en",
    prefetched: _ComposeJobs | None = None,
    deadline: float | None = None,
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
    jobs = prefetched if prefetched and prefetched.dish_id == dish.id else _start_compose(dish, images, descriptions, language)
    deadline = deadline if deadline is not None else _deadline()
    lookup = _wait(jobs.image, deadline, None)
    desc = _wait(jobs.description, deadline, stored_description(dish))

    image = None
    sources = [SourceRef(kind="knowledge_base", label=dish.source_label, url=dish.source_url)]
    if desc.origin == "ai_generated":
        basis = "the Wikipedia article and Venu's dish database" if desc.grounded_on_wikipedia else "Venu's dish database"
        sources.append(SourceRef(kind="ai_model", label=f"Description written by AI (Claude) from {basis}"))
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
        description=DescriptionBlock(
            text=desc.text, origin=desc.origin, language=desc.language, reading_grade=desc.reading_grade
        ),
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


@app.post("/api/identify", response_model=IdentifyResponse, dependencies=[Depends(enforce_rate_limit)])
def identify_dish(
    req: IdentifyRequest,
    translator: Annotated[TranslationService, Depends(get_translation_service)],
    images: Annotated[ImageService, Depends(get_image_service)],
    descriptions: Annotated[DescriptionService, Depends(get_description_service)],
) -> IdentifyResponse:
    deadline = _deadline()
    session = _open_session(req.session_id)
    prefetched = _prefetch(req.text, 1.0, images, descriptions, req.language)
    translation = _translate_within_budget(translator, req.text, req.language, deadline, prefetched)
    return _match_and_route(
        session, req.text, translation=translation, images=images, descriptions=descriptions,
        language=req.language, prefetched=prefetched, deadline=deadline,
    )


@app.post("/api/identify-photo", response_model=IdentifyResponse, dependencies=[Depends(enforce_rate_limit)])
def identify_photo(
    session_id: Annotated[str, Form(min_length=8, max_length=64)],
    photo: Annotated[UploadFile, File()],
    reader: Annotated[PhotoReader, Depends(get_photo_reader)],
    translator: Annotated[TranslationService, Depends(get_translation_service)],
    images: Annotated[ImageService, Depends(get_image_service)],
    descriptions: Annotated[DescriptionService, Depends(get_description_service)],
    language: Annotated[str, Form(min_length=2, max_length=8)] = "en",
) -> IdentifyResponse:
    deadline = _deadline()  # counts the photo reading too: NFR-08 is about the whole wait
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

    prefetched = _prefetch(reading.text, reading.read_quality, images, descriptions, language)
    translation = _translate_within_budget(translator, reading.text, language, deadline, prefetched, reading.language)
    return _match_and_route(
        session, reading.text, reading, translation, images, descriptions, language, prefetched, deadline
    )


@app.post("/api/feedback", response_model=FeedbackResponse)
def feedback(req: FeedbackRequest) -> FeedbackResponse:
    session = _open_session(req.session_id)
    if req.result_id not in session.result_ids:
        raise HTTPException(status_code=404, detail="Unknown result for this session.")

    if req.verdict == "accept":
        session.closed = True
        return ConfirmedResponse(result_id=req.result_id)
    return _handle_failure(session, "rejected")


# Production: the built phone app is served from the same address as the API, so the browser
# only ever talks to this one HTTPS origin (NFR-03, NFR-04). Mounted last so /api/* wins.
if settings.frontend_dist:
    app.mount("/", StaticFiles(directory=settings.frontend_dist, html=True), name="app")
