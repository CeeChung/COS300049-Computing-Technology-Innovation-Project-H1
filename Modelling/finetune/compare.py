# compare.py - DistilBERT vs the feature-based final model on the SAME test rows.
# Answers the brief's "compare against your baseline on the same test set" and shows WHERE
# each model is better (by source and by text length), not just one overall number.
#
# run from the repo root after finetune.py and train_models.py:
#   python Modelling/finetune/compare.py --bert artifacts/distilbert-ai-detector/test_predictions.csv

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score


def metrics(y, p):
    pred = (p >= 0.5).astype(int)
    return {"accuracy": accuracy_score(y, pred), "precision": precision_score(y, pred, zero_division=0),
            "recall": recall_score(y, pred, zero_division=0), "f1": f1_score(y, pred, zero_division=0),
            "roc_auc": roc_auc_score(y, p)}


def mcnemar(y, a, b):
    # paired test: do the two models make significantly different mistakes on the same rows?
    a_ok, b_ok = (a >= 0.5) == y, (b >= 0.5) == y
    n01, n10 = int(np.sum(a_ok & ~b_ok)), int(np.sum(~a_ok & b_ok))
    p = 1.0 if n01 + n10 == 0 else binomtest(min(n01, n10), n01 + n10, 0.5).pvalue
    return n01, n10, p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bert", default="artifacts/distilbert-ai-detector/test_predictions.csv")
    ap.add_argument("--features-preds", default="models/test_predictions.csv", help="from train_models.py")
    ap.add_argument("--feature-model", default=None, help="column to compare (default: best F1 column)")
    ap.add_argument("--meta", default="data/features.csv")
    ap.add_argument("--out", default="models/distilbert_vs_features.csv")
    args = ap.parse_args()

    bert = pd.read_csv(args.bert)
    feat = pd.read_csv(args.features_preds)
    df = bert.merge(feat.drop(columns=["label"]), on="id", how="inner")
    y = df["label"].to_numpy()
    cols = [c for c in feat.columns if c not in ("id", "label")]
    fm = args.feature_model or max(cols, key=lambda c: metrics(y, df[c].to_numpy())["f1"])
    print(f"paired test rows: {len(df):,} | feature model: {fm}")

    tab = pd.DataFrame({"distilbert": metrics(y, df["distilbert"].to_numpy()),
                        fm: metrics(y, df[fm].to_numpy())}).T
    n01, n10, p = mcnemar(y, df["distilbert"].to_numpy(), df[fm].to_numpy())
    print(tab.round(4).to_string())
    print(f"only DistilBERT right: {n01:,} | only {fm} right: {n10:,} | McNemar p = {p:.3g}")

    # where does each model win? (length quintiles and source)
    meta = pd.read_csv(args.meta, usecols=["id", "dataset", "n_tokens"])
    df = df.merge(meta, on="id", how="left")
    df["length"] = pd.qcut(df["n_tokens"], 5, duplicates="drop").astype(str)
    rows = []
    for key in ("dataset", "length"):
        for g, d in df.groupby(key):
            yy = d["label"].to_numpy()
            rows.append({"group": f"{key}={g}", "n": len(d),
                         "acc_distilbert": accuracy_score(yy, d["distilbert"] >= 0.5),
                         f"acc_{fm}": accuracy_score(yy, d[fm] >= 0.5)})
    by = pd.DataFrame(rows)
    print("\n" + by.round(3).to_string(index=False))
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    pd.concat([tab.reset_index().rename(columns={"index": "model"}), by], axis=0).round(4).to_csv(args.out, index=False)
    print(f"\nsaved {args.out}")


if __name__ == "__main__":
    main()
