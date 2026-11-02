# FastAPI entry point: uvicorn app.main:app

from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import errors
from .config import settings
from .middleware import RequestContextMiddleware
from .routes import detect, meta
from .services import integrity, predictor

logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    d = settings.model_dir
    # refuse to start rather than unpickle a model file that has been swapped
    digest = integrity.verify(d / "final_model.joblib", settings.final_model_sha256)
    integrity.verify(d / "sentence_model.joblib", settings.sentence_model_sha256)
    integrity.verify(d / "phrase_lexicon.json", settings.lexicon_sha256)
    app.state.model_version = digest[:12]
    app.state.model_card = json.loads((d / "model_card.json").read_text(encoding="utf-8"))

    # undefended baseline: models live in the server process itself, no worker pool, no queue limit
    predictor.init_worker(str(d), settings.n_boot)
    app.state.pool = SimpleNamespace(ready=True, in_use=0, capacity=0)
    log.info("UNDEFENDED baseline: models loaded in the server process (version %s)", app.state.model_version)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="AI-Generated Text Detector API",
        version="1.0.0",
        description=("Session 23 Group 4, COS30049 Assignment 3. Scores text or documents as AI-generated or "
                     "human-written, with a confidence range and per-sentence scores. Every error uses the same "
                     'JSON shape: `{"error": {"code", "message", "request_id"}}`.'),
        lifespan=lifespan,
        debug=False,
    )
    errors.register(app)
    app.add_middleware(RequestContextMiddleware, max_json_bytes=settings.max_json_bytes,
                       max_upload_bytes=settings.max_upload_bytes, upload_paths={"/api/v1/detect/file"})
    # added last = outermost, so CORS headers are present even on 413 and 500 responses
    app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin], allow_methods=["GET", "POST"],
                       allow_headers=["Content-Type"], expose_headers=["X-Request-ID", "Retry-After"])
    app.include_router(detect.router)
    app.include_router(meta.router)
    return app


app = create_app()
