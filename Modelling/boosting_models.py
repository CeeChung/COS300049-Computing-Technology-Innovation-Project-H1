from __future__ import annotations

import argparse
import os
from pathlib import Path

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "True")

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from xgboost import XGBClassifier
from lightgbm import LGBMClassifier

from baseline_models import load_xy, models as baseline_models, proba, evaluate

def boosting_models(ytr: np.ndarray) -> dict:

    n_pos = int(np.sum(ytr == 1))
    n_neg = int(np.sum(ytr == 0))
    scale_pos_weight = (n_neg / n_pos) if n_pos else 1.0

    return {
        "xgboost": XGBClassifier(
            n_estimators=300,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            eval_metric="logloss",
            scale_pos_weight=scale_pos_weight,
            random_state=42,
            n_jobs=-1,
        ),
        "lightgbm": LGBMClassifier(
            n_estimators=300,
            max_depth=-1,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
            verbosity=-1,
        ),
    }


def plot_feature_importance(fitted: dict, feature_cols: list[str], out_path: str, top_n: int = 20) -> None:

    tree_models = {n: m for n, m in fitted.items() if n in ("random_forest", "xgboost", "lightgbm")}
    if not tree_models:
        print("No tree-based models found for feature importance plotting.")
        return

    fig, axes = plt.subplots(1, len(tree_models), figsize=(6 * len(tree_models), 6), squeeze=False)
    axes = axes[0]

    for ax, (name, model) in zip(axes, tree_models.items()):
        importances = np.asarray(model.feature_importances_, dtype = float)
        importances = importances / importances.sum() if importances.sum() else importances # Normalize

        order = np.argsort(importances)[::-1][:top_n]
        feats = [feature_cols[i] for i in order][::-1]
        vals = importances[order][::-1]

        ax.barh(feats, vals, color='skyblue')
        ax.set_title(name)
        ax.set_xlabel("Relative Importance")

    fig.suptitle("Feature Importance Comparison", y=1.02, fontsize=16)
    fig.tight_layout()

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150, bbox_inches='tight')
    plt.close(fig)
    print(f"Feature importance plot saved to {out_path}")

def main():
    ap = argparse.ArgumentParser(description="Train and evaluate boosting models.")
    ap.add_argument("--features", default="data/features.csv")
    ap.add_argument("--out", default="models/all_models_metrics.csv")
    ap.add_argument("--importance-out", default="models/feature_importance.png")
    args = ap.parse_args()

    Xtr, ytr, Xte, yte, feature_cols = load_xy(args.features)

    all_models = {**baseline_models(), **boosting_models(ytr)}

    rows = []
    fitted_models = {}

    for name, model in all_models.items():
        print(f"Training and evaluating model: {name}")
        result = evaluate(name, model, Xtr, ytr, Xte, yte)
        rows.append(result)
        fitted_models[name] = model

    res = pd.DataFrame(rows).set_index("model")
    order = ["logreg", "linear_svm", "random_forest", "xgboost", "lightgbm"]
    res = res.reindex([m for m in order if m in res.index])

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    res.to_csv(args.out)
    print("\n" + res.round(4).to_string())
    print(f"\"\nMetrics saved to {args.out}")

    plot_feature_importance(fitted_models, feature_cols, args.importance_out)

if __name__ == "__main__":
    main()
