import os
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]


def _hash(p):
    import hashlib
    return hashlib.sha256((BACKEND / p).read_bytes()).hexdigest()


@pytest.fixture(scope="session")
def client():
    # small, fast settings for the test run; still exercises the real worker pool and hash check
    os.environ.update(
        FINAL_MODEL_SHA256=_hash("models/final_model.joblib"),
        SENTENCE_MODEL_SHA256=_hash("models/sentence_model.joblib"),
        LEXICON_SHA256=_hash("models/phrase_lexicon.json"),
        WORKERS="1", QUEUE_SIZE="2", N_BOOT="20", JOB_TIMEOUT_S="20",
        FRONTEND_ORIGIN="http://localhost:5173", LOG_LEVEL="WARNING",
    )
    import importlib
    from app import config
    importlib.reload(config)
    import app.main as main
    importlib.reload(main)
    from fastapi.testclient import TestClient
    with TestClient(main.create_app()) as c:
        yield c
