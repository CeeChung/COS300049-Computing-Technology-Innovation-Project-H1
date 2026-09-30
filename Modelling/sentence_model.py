# sentence_model.py - P3: train the sentence-level scorer used to colour a passage.
# Why a second model: the document model learned from whole texts, and features such as
# type-token ratio depend on length (a 3-sentence window has TTR ~0.8, a full essay ~0.45).
# Feeding it short windows is out-of-distribution, so we train on windows of the same size
# we score at prediction time. Each window inherits its document's label.
#
# run from the repo root:  python Modelling/sentence_model.py

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import common as C
from scoring import split_sentences, WINDOW
import train_models as TM


def make_windows(df, per_doc, seed=42):
    rng = np.random.default_rng(seed)
    rows = []
    for doc_id, text, label in zip(df["id"], df["text"], df["label"]):
        sents = [s for _, _, s in split_sentences(str(text))]
        n = len(sents)
        if n == 0:
            continue
        starts = [0] if n <= WINDOW else rng.choice(n - WINDOW + 1, min(per_doc, n - WINDOW + 1), replace=False)
        for s in starts:
            rows.append({"doc_id": doc_id, "label": label, "text": " ".join(sents[s:s + WINDOW])})
    return pd.DataFrame(rows)


def build(df, split, n_docs, per_doc, seed):
    # windows are cut from documents of ONE split only, so no document leaks across train/val/test
    part = df[df["split"] == split]
    if n_docs and len(part) > n_docs:
        part = part.groupby("label").sample(frac=n_docs / len(part), random_state=seed)  # keeps class ratio
    w = make_windows(part, per_doc, seed)
    X = C.extract_many(w["text"])
    return w, X


def main():
    ap = argparse.ArgumentParser(description="Train the sentence-window scorer.")
    ap.add_argument("--text", default="data/unified_clean.csv")
    ap.add_argument("--train-docs", type=int, default=30000)
    ap.add_argument("--eval-docs", type=int, default=5000)
    ap.add_argument("--per-doc", type=int, default=3, help="windows sampled per document")
    ap.add_argument("--out", default="models/sentence_model.joblib")
    args = ap.parse_args()

    df = pd.read_csv(args.text, usecols=["id", "text", "label", "split"])
    data = {}
    for split, n in [("train", args.train_docs), ("val", args.eval_docs), ("test", args.eval_docs)]:
        w, X = build(df, split, n, args.per_doc, seed=42)
        data[split] = (w, X)
        print(f"{split}: {w['doc_id'].nunique():,} docs -> {len(w):,} windows")

    cols = list(data["train"][1].columns)
    Xtr, ytr = C.to_matrix(data["train"][1], cols), data["train"][0]["label"].to_numpy()
    Xva, yva = C.to_matrix(data["val"][1], cols), data["val"][0]["label"].to_numpy()
    Xte, yte = C.to_matrix(data["test"][1], cols), data["test"][0]["label"].to_numpy()

    # same booster family as the document model, early-stopped on validation windows
    model, params = TM.fit("lightgbm", {"num_leaves": 63}, Xtr, ytr, Xva, yva)
    res = pd.DataFrame([{"level": f"{WINDOW}-sentence window", **C.scores(yte, model.predict_proba(Xte)[:, 1])}])
    print("\n=== window-level test metrics (one window = what colours one sentence) ===")
    print(res.round(4).to_string(index=False))

    C.save_bundle(args.out, model=model, name="lightgbm-window", params=params,
                  feature_cols=cols, threshold=0.5, window=WINDOW)
    res.round(4).to_csv(Path(args.out).with_name("sentence_model_metrics.csv"), index=False)
    print(f"\nsaved: {args.out}")


if __name__ == "__main__":
    main()
