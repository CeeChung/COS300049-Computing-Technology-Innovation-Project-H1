# detection endpoints; plain def so FastAPI runs them in a thread and the event loop stays free

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, File, Request, UploadFile

from ..config import settings
from ..errors import ApiError
from ..ml.limits import InputLimitError, UnreadableInput
from ..schemas import DetectRequest, DetectResponse
from ..services import predictor, uploads
from .examples import DETECT_REQUEST, DETECT_RESPONSE, responses

router = APIRouter(prefix="/api/v1", tags=["Detection"])


def _run(request: Request, fn, *args) -> DetectResponse:
    # every model call goes through the worker pool (DoS defence); limit errors raised inside a worker
    # come back here and become 413 / 422 in the shared error format
    state = request.app.state
    try:
        result = state.pool.run(fn, *args)
    except InputLimitError as e:
        raise ApiError(413, e.code, e.message)
    except UnreadableInput:
        raise ApiError(422, "UNREADABLE_FILE", "The file could not be read. It may be damaged or password-protected.")
    return DetectResponse(**result, model_version=state.model_version)


@router.post(
    "/detect",
    response_model=DetectResponse,
    summary="Check pasted text",
    description=(
        "Scores pasted text as AI-generated or human-written. Returns the overall probability, a 95% range, "
        "a verdict, a score for every sentence and the 20 style features the model used. "
        f"Text must be 1 to {settings.max_text_chars:,} characters; under 25 words the score is unreliable "
        "and a warning is returned."
    ),
    responses={200: {"content": {"application/json": {"example": DETECT_RESPONSE}}}, **responses(413, 422, 500, 503)},
)
def detect_text(request: Request, body: Annotated[DetectRequest, Body(openapi_examples=DETECT_REQUEST)]):
    return _run(request, predictor.score_text_job, body.text)


@router.post(
    "/detect/file",
    response_model=DetectResponse,
    summary="Check an uploaded file",
    description=(
        "Scores the text inside an uploaded .txt, .md, .html, .docx, .pdf, .png or .jpg file "
        f"(at most {settings.max_upload_bytes // 1_000_000} MB). Images and scanned PDFs are read with OCR. "
        "The filename is checked for path tricks, and the file's bytes must match its extension; "
        "the Content-Type header is ignored. PDFs over 20 pages, scans over 5 pages and images over "
        "12 megapixels are refused with 413."
    ),
    responses={200: {"content": {"application/json": {"example": DETECT_RESPONSE}}},
               **responses(400, 413, 415, 422, 500, 503)},
)
def detect_file(request: Request, file: Annotated[UploadFile, File(description="The document or image to check.")]):
    # the upload defence runs cheapest check first: name -> size -> real bytes. Only a file that
    # passes all three is handed to the worker pool, and it is never written to disk
    ext = uploads.check_filename(file.filename)
    data = uploads.read_limited(file, settings.max_upload_bytes)
    uploads.check_content(data, ext)
    return _run(request, predictor.score_file_job, data, ext)
