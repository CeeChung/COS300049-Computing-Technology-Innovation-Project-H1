# unsafe file upload defence: the filename, the declared type and the bytes are all distrusted

from __future__ import annotations

import io
import re
import zipfile
from urllib.parse import unquote

from fastapi import UploadFile

from ..errors import ApiError

ALLOWED_EXT = {".txt", ".md", ".html", ".htm", ".docx", ".pdf", ".png", ".jpg", ".jpeg"}
TEXT_EXT = {".txt", ".md", ".html", ".htm"}
MAX_NAME_LEN = 255
CHUNK = 64 * 1024

# magic numbers of formats that must never arrive dressed as a text file
_BINARY_MAGIC = (b"MZ", b"\x7fELF", b"PK\x03\x04", b"%PDF-", b"\x89PNG", b"\xff\xd8\xff", b"\xcf\xfa\xed\xfe", b"#!")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def check_filename(raw: str | None) -> str:
    if not raw:
        raise ApiError(400, "MISSING_FILENAME", "The upload has no filename.")
    # decode %2e%2e%2f style tricks first, twice catches double encoding
    name = unquote(unquote(raw))
    bad = (
        len(name) > MAX_NAME_LEN
        or "/" in name or "\\" in name
        or ".." in name
        or ":" in name                      # Windows drive letters and alternate data streams
        or _CONTROL.search(name) is not None
        or name.strip(" .") != name         # trailing dots/spaces are silently dropped by Windows
    )
    if bad:
        raise ApiError(400, "INVALID_FILENAME", "The filename contains characters or path parts that are not allowed.")
    ext = ("." + name.rsplit(".", 1)[-1].lower()) if "." in name else ""
    if ext not in ALLOWED_EXT:
        raise ApiError(415, "UNSUPPORTED_FILE_TYPE",
                       "Only .txt, .md, .html, .docx, .pdf, .png and .jpg files can be checked.")
    return ext


def read_limited(file: UploadFile, max_bytes: int) -> bytes:
    # counted chunk by chunk, so an oversized file is refused without holding all of it
    buf, total = bytearray(), 0
    while chunk := file.file.read(CHUNK):
        total += len(chunk)
        if total > max_bytes:
            raise ApiError(413, "FILE_TOO_LARGE", f"Files must be {max_bytes // 1_000_000} MB or smaller.")
        buf += chunk
    if total == 0:
        raise ApiError(422, "EMPTY_FILE", "The uploaded file is empty.")
    return bytes(buf)


def _mismatch() -> ApiError:
    return ApiError(415, "CONTENT_TYPE_MISMATCH", "The file's contents do not match its extension.")


def _check_image(data: bytes, expected: str) -> None:
    from PIL import Image
    try:
        with Image.open(io.BytesIO(data)) as img:
            fmt = img.format
            img.verify()                    # walks the chunks/markers without decoding pixels
    except Exception:
        raise _mismatch()
    if fmt != expected:
        raise _mismatch()


def _check_docx(data: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = z.namelist()
    except zipfile.BadZipFile:
        raise _mismatch()
    if "[Content_Types].xml" not in names or "word/document.xml" not in names:
        raise _mismatch()
    # zip slip: an entry that would land outside the archive folder if anyone extracted it
    if any(n.startswith(("/", "\\")) or ".." in n.split("/") or "\\" in n or ":" in n for n in names):
        raise ApiError(415, "UNSAFE_ARCHIVE", "The Word file contains unsafe entry names.")


def _check_text(data: bytes) -> None:
    if data.startswith(_BINARY_MAGIC) or b"\x00" in data:
        raise _mismatch()
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        raise ApiError(415, "NOT_UTF8", "Text files must be UTF-8 encoded.")


def check_content(data: bytes, ext: str) -> None:
    # the client's Content-Type header is ignored: only the bytes decide what the file is
    if ext == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise _mismatch()
    elif ext == ".png":
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise _mismatch()
        _check_image(data, "PNG")
    elif ext in (".jpg", ".jpeg"):
        if not data.startswith(b"\xff\xd8\xff"):
            raise _mismatch()
        _check_image(data, "JPEG")
    elif ext == ".docx":
        _check_docx(data)
    elif ext in TEXT_EXT:
        _check_text(data)
