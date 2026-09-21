# baseline_models.py - required classification baselines for AI-vs-human detection.
# Trains Logistic Regression, Linear SVM and Random Forest on the feature table
# and evaluates them on the held-out test split.

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    roc_auc_score, confusion_matrix,
)

# metadata columns that are NOT features
META = {"id", "label", "generator", "domain", "dataset", "n_tokens", "split"}


def load_xy(features_csv: str):
    df = pd.read_csv(features_csv)
    feature_cols = [c for c in df.columns if c not in META]

    train = df[df["split"] == "train"]
    test = df[df["split"] == "test"]

    def matrix(part):
        X = part[feature_cols].replace([np.inf, -np.inf], np.nan).fillna(0.0).to_numpy()
        y = part["label"].to_numpy()
        return X, y

    Xtr, ytr = matrix(train)
    Xte, yte = matrix(test)
    print(f"features: {len(feature_cols)} | train: {len(ytr):,} | test: {len(yte):,}")
    return Xtr, ytr, Xte, yte, feature_cols


def models():
    # class_weight balances the ~60/40 human/AI split so models don't just
    # predict the majority class.
    return {
        # scale features first (LogReg and SVM are scale-sensitive)
        "logreg": make_pipeline(
            StandardScaler(),
            LogisticRegression(max_iter=2000, class_weight="balanced"),
        ),
        # LinearSVC has no predict_proba, so wrap it to get calibrated probabilities
        "linear_svm": make_pipeline(
            StandardScaler(),
            CalibratedClassifierCV(LinearSVC(class_weight="balanced"), cv=3),
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=200, class_weight="balanced", n_jobs=-1, random_state=42,
        ),
    }


def proba(model, X):
    if hasattr(model, "predict_proba"):
        return model.predict_proba(X)[:, 1]
    scores = model.decision_function(X)
    return 1.0 / (1.0 + np.exp(-scores))


def evaluate(name, model, Xtr, ytr, Xte, yte):
    model.fit(Xtr, ytr)
    p = proba(model, Xte)
    pred = (p >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(yte, pred, labels=[0, 1]).ravel()
    return {
        "model": name,
        "accuracy": accuracy_score(yte, pred),
        "precision": precision_score(yte, pred, zero_division=0),
        "recall": recall_score(yte, pred, zero_division=0),
        "f1": f1_score(yte, pred, zero_division=0),
        "roc_auc": roc_auc_score(yte, p) if len(np.unique(yte)) == 2 else float("nan"),
        "tp": int(tp), "fp": int(fp), "tn": int(tn), "fn": int(fn),
    }


def main():
    ap = argparse.ArgumentParser(description="Train baseline classifiers on the feature table.")
    ap.add_argument("--features", default="data/features.csv")
    ap.add_argument("--out", default="models/baseline_metrics.csv")
    args = ap.parse_args()

    Xtr, ytr, Xte, yte, _ = load_xy(args.features)
    rows = [evaluate(name, m, Xtr, ytr, Xte, yte) for name, m in models().items()]
    res = pd.DataFrame(rows).set_index("model")

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    res.to_csv(args.out)
    print("\n" + res.round(4).to_string())
    print(f"\nsaved metrics to {args.out}")


if __name__ == "__main__":
    main()
