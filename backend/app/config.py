# settings come from environment variables (or backend/.env), never from source code

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")


def _int(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


@dataclass(frozen=True)
class Settings:
    frontend_origin: str
    model_dir: Path
    final_model_sha256: str
    sentence_model_sha256: str
    lexicon_sha256: str
    max_text_chars: int
    max_upload_bytes: int
    max_json_bytes: int
    workers: int
    queue_size: int
    job_timeout_s: int
    n_boot: int
    log_level: str


def load_settings() -> Settings:
    return Settings(
        frontend_origin=os.environ.get("FRONTEND_ORIGIN", "http://localhost:5173"),
        model_dir=Path(os.environ.get("MODEL_DIR", BACKEND_DIR / "models")),
        final_model_sha256=os.environ.get("FINAL_MODEL_SHA256", ""),
        sentence_model_sha256=os.environ.get("SENTENCE_MODEL_SHA256", ""),
        lexicon_sha256=os.environ.get("LEXICON_SHA256", ""),
        max_text_chars=_int("MAX_TEXT_CHARS", 20_000),
        max_upload_bytes=_int("MAX_UPLOAD_BYTES", 2_000_000),
        # 20,000 characters of JSON-escaped text fits well inside this
        max_json_bytes=_int("MAX_JSON_BYTES", 256_000),
        workers=_int("WORKERS", 2),
        queue_size=_int("QUEUE_SIZE", 4),
        job_timeout_s=_int("JOB_TIMEOUT_S", 10),
        n_boot=_int("N_BOOT", 100),
        log_level=os.environ.get("LOG_LEVEL", "INFO"),
    )


settings = load_settings()
