# one JSON error shape for every failure: {"error": {"code", "message", "request_id", "fields"?}}

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import settings

STATUS_CODES = {
    400: "BAD_REQUEST", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED", 413: "PAYLOAD_TOO_LARGE",
    415: "UNSUPPORTED_MEDIA_TYPE", 422: "VALIDATION_ERROR", 500: "INTERNAL_ERROR", 503: "SERVICE_UNAVAILABLE",
}


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, headers: dict | None = None, fields: list | None = None):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message
        self.headers, self.fields = headers or {}, fields


def error_body(code: str, message: str, request_id: str | None, fields: list | None = None) -> dict:
    err = {"code": code, "message": message, "request_id": request_id}
    if fields:
        err["fields"] = fields
    return {"error": err}


def error_response(status: int, code: str, message: str, request_id: str | None,
                   headers: dict | None = None, fields: list | None = None) -> JSONResponse:
    return JSONResponse(status_code=status, content=error_body(code, message, request_id, fields), headers=headers)


def _rid(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _field_name(loc) -> str:
    # drop the "body"/"query" prefix so the front end can match the message to its input
    parts = [str(p) for p in loc if p not in ("body", "query", "path")]
    return ".".join(parts) or "body"


async def api_error_handler(request: Request, exc: ApiError):
    return error_response(exc.status, exc.code, exc.message, _rid(request), exc.headers, exc.fields)


async def http_error_handler(request: Request, exc: StarletteHTTPException):
    message = {404: "No endpoint exists at this address.", 405: "This method is not allowed on this endpoint."}
    return error_response(exc.status_code, STATUS_CODES.get(exc.status_code, "HTTP_ERROR"),
                          message.get(exc.status_code, str(exc.detail)), _rid(request), getattr(exc, "headers", None))


async def validation_error_handler(request: Request, exc: RequestValidationError):
    if any(e["type"] == "json_invalid" for e in exc.errors()):
        return error_response(422, "INVALID_JSON", "The request body is not valid JSON.", _rid(request))
    fields = [{"field": _field_name(e["loc"]), "message": e["msg"]} for e in exc.errors()]
    # text over the length limit is "too large", not "malformed"
    if any(e["type"] == "string_too_long" and _field_name(e["loc"]) == "text" for e in exc.errors()):
        return error_response(413, "TEXT_TOO_LONG", f"Text must be {settings.max_text_chars:,} characters or fewer.", _rid(request), fields=fields)
    return error_response(422, "VALIDATION_ERROR", "The request is not valid. Check the listed fields.", _rid(request), fields=fields)


def register(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
