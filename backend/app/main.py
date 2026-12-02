"""API Gateway — the only entry point the client talks to (NFR-03, NFR-04)."""

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from . import __version__
from .config import get_settings
from .knowledge_base import identify
from .routing import after_failure, route_by_confidence
from .schemas import (
    REVIEW_LABELS,
    Candidate,
    ClarifyResponse,
    ConfirmedResponse,
    DescriptionBlock,
    DishResult,
    FallbackResponse,
    FeedbackRequest,
    FeedbackResponse,
    IdentifyRequest,
    IdentifyResponse,
    SourceRef,
)
from .sessions import SessionState, store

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
}


@app.get("/api/health")
def health() -> dict:
    """Liveness check. Reports whether an AI key is configured, never the key itself."""
    return {
        "status": "ok",
        "version": __version__,
        "ai_configured": settings.anthropic_api_key is not None,
    }


def _handle_failure(
    session: SessionState, reason: str, best_guess: Candidate | None = None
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
    )


def _closed_error() -> HTTPException:
    return HTTPException(status_code=409, detail="This lookup has ended. Start a new one.")


@app.post("/api/identify", response_model=IdentifyResponse)
def identify_dish(req: IdentifyRequest) -> IdentifyResponse:
    session = store.get(req.session_id)
    if session.closed:
        raise _closed_error()

    match = identify(req.text)
    if match is None:
        return _handle_failure(session, "no_match")

    if route_by_confidence(match.confidence, settings.confidence_threshold) == "clarify":
        guess = Candidate(dish_name=match.dish.name, confidence=match.confidence)
        return _handle_failure(session, "low_confidence", best_guess=guess)

    now = datetime.now(timezone.utc)
    result_id = uuid.uuid4().hex
    session.result_ids.add(result_id)
    dish = match.dish
    return DishResult(
        result_id=result_id,
        dish_id=dish.id,
        dish_name=dish.name,
        image=None,  # slice 5: Image Retrieval Service
        image_status="unavailable",
        description=DescriptionBlock(text=dish.description, origin="knowledge_base"),
        confidence=match.confidence,
        review_status="likely_match",
        review_label=REVIEW_LABELS["likely_match"],
        sources=[SourceRef(kind="knowledge_base", label=dish.source_label, url=dish.source_url)],
        generated_at=now,
        delete_after=now + timedelta(hours=settings.retention_hours),
    )


@app.post("/api/feedback", response_model=FeedbackResponse)
def feedback(req: FeedbackRequest) -> FeedbackResponse:
    session = store.get(req.session_id)
    if session.closed:
        raise _closed_error()
    if req.result_id not in session.result_ids:
        raise HTTPException(status_code=404, detail="Unknown result for this session.")

    if req.verdict == "accept":
        session.closed = True
        return ConfirmedResponse(result_id=req.result_id)
    return _handle_failure(session, "rejected")
