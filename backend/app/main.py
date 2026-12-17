"""FastAPI entrypoint for SENTINEL AI backend."""

from __future__ import annotations

import sys
from pathlib import Path

# Support running directly inside backend/ (e.g., `uvicorn app.main:app`) as well as repo root.
_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from backend.app.api.health import router as health_router  # noqa: E402
from backend.app.api.router import api_v1_router  # noqa: E402
from backend.app.core.config import get_settings  # noqa: E402
from backend.app.core.errors import RequestIDMiddleware, register_exception_handlers  # noqa: E402


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()
    app = FastAPI(
        title="SENTINEL AI API",
        version=settings.app_version,
        description="Memory-Powered Intelligent Incident Response Agent API",
    )
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(api_v1_router)
    return app


app = create_app()
