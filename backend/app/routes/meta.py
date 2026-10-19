# model card for the About page and liveness for monitoring and the DoS demo

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from ..config import settings
from ..ml.limits import LIMITS
from ..schemas import Health, ModelInfo
from ..services.uploads import ALLOWED_EXT
from .examples import responses

router = APIRouter(prefix="/api/v1", tags=["Service"])


@router.get(
    "/model",
    response_model=ModelInfo,
    summary="Describe the model",
    description=("Model name, version (hash prefix), decision threshold, held-out test metrics from Assignment 2, "
                 "the average of each feature for human and AI test texts (for chart reference lines), "
                 "and the input limits the API enforces."),
    responses=responses(500),
)
def model_info(request: Request):
    card = request.app.state.model_card
    return ModelInfo(
        name=card["name"],
        version=request.app.state.model_version,
        threshold=card["threshold"],
        test_metrics=card["test_metrics"],
        features=card["features"],
        limits={"max_text_chars": settings.max_text_chars, "max_upload_bytes": settings.max_upload_bytes,
                "pdf_max_pages": LIMITS.pdf_max_pages, "ocr_max_pages": LIMITS.ocr_max_pages,
                "image_max_pixels": LIMITS.image_max_pixels},
        accepted_file_types=sorted(ALLOWED_EXT),
    )


@router.get(
    "/health",
    response_model=Health,
    summary="Check the service is up",
    description=("Answers without touching the worker pool, so it stays fast while the detector is busy. "
                 "Returns 503 until the models are loaded."),
    responses={503: {"model": Health, "description": "Models still loading",
                     "content": {"application/json": {"example": {"status": "starting", "model_loaded": False,
                                                                 "jobs_in_progress": 0, "capacity": 6}}}}},
)
async def health(request: Request):
    pool = getattr(request.app.state, "pool", None)
    ready = bool(pool and pool.ready)
    body = Health(status="ok" if ready else "starting", model_loaded=ready,
                  jobs_in_progress=pool.in_use if pool else 0, capacity=pool.capacity if pool else 0)
    return body if ready else JSONResponse(status_code=503, content=body.model_dump())
