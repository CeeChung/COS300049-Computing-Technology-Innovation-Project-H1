# common.py - shared helpers for the modelling and evaluation scripts.
# Every script loads the same frozen split and uses the same metrics, so results are comparable.

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import joblib
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score, roc_auc_score,
)

# repo root = first parent folder that contains "Data processing" (works from Modelling/ or a subfolder)
ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Data processing").is_dir())
# make the Data processing modules (features, clean, input_adapters, ...) importable from here
sys.path.insert(0, str(ROOT / "Data processing"))

META = {"id", "label", "generator", "domain", "dataset", "n_tokens", "split"}
FINAL_MODEL = "models/final_model.joblib"

# report palette (same meaning in every figure as the data-analysis figures)
HUMAN, AI = "#2a78d6", "#eb6834"
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
CATEGORICAL = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#4a3aa7"]
NICE = {
    "ttr": "Type-token ratio", "hapax_ratio": "Hapax ratio", "yules_k": "Yule's K",
    "stopword_ratio": "Stopword ratio", "mean_word_len": "Mean word length",
    "uppercase_ratio": "Uppercase ratio", "n_sentences": "Sentence count",
    "sent_len_mean": "Sentence length (mean)", "sent_len_std": "Sentence length (std)",
    "sent_len_cv": "Burstiness (CV)", "comma_ratio": "Comma ratio",
    "semicolon_ratio": "Semicolon ratio", "exclaim_ratio": "Exclamation ratio",
    "question_ratio": "Question-mark ratio", "flesch_reading_ease": "Flesch reading ease",
    "gunning_fog": "Gunning fog", "smog_index": "SMOG index",
    "avg_syllables_per_word": "Syllables per word",
}

# generator name -> model family (checked in order), for per-family error rates
FAMILIES = {
    "GPT / ChatGPT": ["chatgpt", "chat_gpt", "gpt4"], "Mistral": ["mistral"], "Llama": ["llama"],
    "Claude": ["claude"], "PaLM": ["palm"], "Falcon": ["falcon"], "Cohere": ["cohere"],
}


def family(generator):
    g = str(generator).lower()
    if g == "human":
        return "Human"
    return next((f for f, keys in FAMILIES.items() if any(k in g for k in keys)), "Other")


def feature_cols(df):
    return [c for c in df.columns if c not in META]


def to_matrix(df, cols):
    # inf/NaN only appear on degenerate texts (e.g. one sentence) -> neutral 0
    return df[cols].replace([np.inf, -np.inf], np.nan).fillna(0.0).to_numpy(dtype=np.float32)


def load_splits(features_csv):
    df = pd.read_csv(features_csv)
    cols = feature_cols(df)
    parts = {s: df[df["split"] == s].reset_index(drop=True) for s in ("train", "val", "test")}
    return df, parts, cols


def scores(y, p, threshold=0.5):
    pred = (p >= threshold).astype(int)
    return {
        "accuracy": accuracy_score(y, pred),
        "precision": precision_score(y, pred, zero_division=0),
        "recall": recall_score(y, pred, zero_division=0),
        "f1": f1_score(y, pred, zero_division=0),
        "roc_auc": roc_auc_score(y, p) if len(np.unique(y)) == 2 else float("nan"),
    }


def save_bundle(path, **bundle):
    # model + the exact feature order + threshold travel together, so predict.py can't mismatch columns
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, path, compress=3)


def load_bundle(path=FINAL_MODEL):
    return joblib.load(path)


def plot_setup():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9,
        "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
        "legend.frameon": False, "savefig.dpi": 200, "savefig.bbox": "tight",
    })
    return plt


def save_fig(fig, out_dir, name):
    import matplotlib.pyplot as plt
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    fig.savefig(Path(out_dir) / f"{name}.png")
    plt.close(fig)
    print(f"  figure: {Path(out_dir) / name}.png")


def extract_many(texts, workers=None, chunksize=64):
    # feature extraction is pure Python (slow), so spread it over CPU cores for big batches.
    # Each worker is a full Python process; on Windows every one re-imports numpy, and OpenBLAS
    # starts one thread per core inside each of them -> with many cores that exhausts memory.
    # So: few workers, one BLAS thread each, and a sequential fallback if a worker still dies.
    import os
    import features as feat
    from concurrent.futures import ProcessPoolExecutor
    from concurrent.futures.process import BrokenProcessPool
    texts = list(texts)
    if workers is None:
        workers = int(os.environ.get("AI_DETECT_WORKERS", min(4, max(1, (os.cpu_count() or 2) - 1))))
    if len(texts) < 2000 or workers <= 1:
        return pd.DataFrame([feat.extract_features(t) for t in texts])
    for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ.setdefault(var, "1")                 # inherited by the worker processes
    try:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            return pd.DataFrame(list(ex.map(feat.extract_features, texts, chunksize=chunksize)))
    except (BrokenProcessPool, MemoryError, OSError) as e:
        print(f"  parallel feature extraction failed ({type(e).__name__}); running on one core instead")
        return pd.DataFrame([feat.extract_features(t) for t in texts])
