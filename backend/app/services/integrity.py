# unsafe model loading guard: joblib unpickles, so only a file with the recorded hash is ever loaded

from __future__ import annotations

import hashlib
from pathlib import Path


class ModelIntegrityError(RuntimeError):
    pass


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(path: Path, expected: str) -> str:
    # called from main.py before any joblib.load: a swapped .joblib could run code while it is unpickled,
    # so the file is hashed first and any mismatch stops the server from starting
    if not expected:
        raise ModelIntegrityError(f"No SHA-256 recorded for {path.name}; set it in .env before starting.")
    if not path.exists():
        raise ModelIntegrityError(f"Model file missing: {path.name}")
    actual = sha256(path)
    if actual != expected.lower():
        raise ModelIntegrityError(f"{path.name} does not match its recorded SHA-256; refusing to load it.")
    return actual
