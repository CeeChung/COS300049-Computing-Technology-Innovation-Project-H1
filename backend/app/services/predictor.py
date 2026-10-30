# runs inside each worker process: models are loaded once when the worker starts

from __future__ import annotations

import os
from pathlib import Path

import joblib

from ..ml import features, input_adapters, phrases, scoring
from ..ml.limits import InputLimitError, UnreadableInput

_STATE: dict = {}

VERDICTS = {"likely AI": "ai", "likely human": "human", "uncertain": "uncertain"}


def init_worker(model_dir: str, n_boot: int) -> None:
    # one BLAS thread per worker, otherwise every process grabs every core
    for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ.setdefault(var, "1")
    d = Path(model_dir)
    _STATE["doc"] = joblib.load(d / "final_model.joblib")
    _STATE["sent"] = joblib.load(d / "sentence_model.joblib")
    features.set_lexicon(phrases.load_lexicon(d / "phrase_lexicon.json"))
    _STATE["n_boot"] = n_boot
    # first prediction warms up XGBoost/LightGBM so the first real request is not slow
    scoring.score_text("Warm up the models with one short sentence. And another one.", _STATE["doc"], _STATE["sent"], n_boot=1)


def ping() -> bool:
    return "doc" in _STATE


def _score(loaded: dict) -> dict:
    # the whole model pipeline for one input; returns plain types because the result is pickled back
    # from the worker process to the main process
    r = scoring.score_text(loaded["text"], _STATE["doc"], _STATE["sent"], combine="blend", n_boot=_STATE["n_boot"])
    feats = features.extract_features(loaded["text"])
    warnings = list(loaded["notes"])
    if r["short_text_warning"] and not any("fewer than 25 words" in w for w in warnings):
        warnings.append("fewer than 25 words: score is unreliable")
    return {
        "verdict": VERDICTS[r["verdict"]],
        "probability": r["doc_prob"],
        "ci_low": r["ci_low"],
        "ci_high": r["ci_high"],
        "n_words": r["n_tokens"],
        "n_sentences": r["n_sentences"],
        "sentences": [{"index": i, "start": s["start"], "end": s["end"], "text": s["text"], "probability": s["prob"]}
                      for i, s in enumerate(r["sentences"])],
        "features": {k: float(feats.get(k, 0.0)) for k in _STATE["doc"]["feature_cols"]},
        "input": {"source": loaded["source"], "steps": loaded["steps"]},
        "warnings": warnings,
        "scored_text": loaded["text"],
    }


def score_text_job(text: str) -> dict:
    return _score(input_adapters.load_input(text, "paste"))


def score_file_job(data: bytes, ext: str) -> dict:
    try:
        loaded = input_adapters.load_input(data, ext)
    except InputLimitError:
        raise
    except Exception:
        # parser internals stay in the worker; "from None" also keeps the error picklable
        raise UnreadableInput(f"could not read {ext} file") from None
    return _score(loaded)
