# request id, body size limit and security headers, applied before any route runs

from __future__ import annotations

import json
import logging
import time
import uuid

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .errors import error_body

log = logging.getLogger("app.access")


class _BodyTooLarge(Exception):
    pass


class RequestContextMiddleware:
    # pure ASGI so it can stop an upload mid-stream, which BaseHTTPMiddleware cannot
    def __init__(self, app: ASGIApp, max_json_bytes: int, max_upload_bytes: int, upload_paths: set[str]):
        self.app = app
        self.max_json = max_json_bytes
        # multipart adds boundaries and headers around the file itself
        self.max_upload = max_upload_bytes + 64 * 1024
        self.upload_paths = upload_paths

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        request_id = uuid.uuid4().hex[:12]
        scope.setdefault("state", {})["request_id"] = request_id
        limit = self.max_upload if scope["path"] in self.upload_paths else self.max_json
        started = time.perf_counter()
        status = {"code": 500, "sent": False}

        # every response passes through here, so the request id and security headers are added in one place
        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                status["code"], status["sent"] = message["status"], True
                headers = list(message.get("headers", []))
                headers += [(b"x-request-id", request_id.encode()),
                            (b"x-content-type-options", b"nosniff"),
                            (b"x-frame-options", b"DENY"),
                            (b"referrer-policy", b"no-referrer")]
                if scope["path"].startswith("/api/"):
                    headers += [(b"cache-control", b"no-store"),
                                (b"content-security-policy", b"default-src 'none'; frame-ancestors 'none'")]
                message["headers"] = headers
            await send(message)

        # size check, step 1: a declared Content-Length over the limit is refused before reading a byte
        declared = dict(scope.get("headers", [])).get(b"content-length")
        if declared is not None and declared.isdigit() and int(declared) > limit:
            await self._reject(send_wrapper, request_id, limit)
            return self._log(scope, status["code"], started, request_id)

        # step 2: count the bytes as they stream in, because Content-Length can be missing or a lie
        received = 0

        async def receive_wrapper() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    raise _BodyTooLarge()
            return message

        try:
            await self.app(scope, receive_wrapper, send_wrapper)
        except _BodyTooLarge:
            if not status["sent"]:
                await self._reject(send_wrapper, request_id, limit)
        except Exception:
            # last line of defence: the traceback goes to the log, the client gets the shared format
            log.exception("unhandled error on %s %s [%s]", scope["method"], scope["path"], request_id)
            if not status["sent"]:
                await self._send_json(send_wrapper, 500, error_body(
                    "INTERNAL_ERROR", "Something went wrong on our side. Please try again.", request_id))
        self._log(scope, status["code"], started, request_id)

    async def _reject(self, send: Send, request_id: str, limit: int) -> None:
        await self._send_json(send, 413, error_body(
            "PAYLOAD_TOO_LARGE", f"The request body is larger than the {limit // 1000:,} KB this endpoint accepts.",
            request_id))

    async def _send_json(self, send: Send, status: int, content: dict) -> None:
        body = json.dumps(content, separators=(",", ":")).encode()
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})

    def _log(self, scope: Scope, code: int, started: float, request_id: str) -> None:
        log.info("%s %s -> %s in %.0f ms [%s]", scope["method"], scope["path"], code,
                 (time.perf_counter() - started) * 1000, request_id)
