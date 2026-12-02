"""API Gateway — the only entry point the client talks to (NFR-03, NFR-04)."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import __version__
from .config import get_settings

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


@app.get("/api/health")
def health() -> dict:
    """Liveness check. Reports whether an AI key is configured, never the key itself."""
    return {
        "status": "ok",
        "version": __version__,
        "ai_configured": settings.anthropic_api_key is not None,
    }
