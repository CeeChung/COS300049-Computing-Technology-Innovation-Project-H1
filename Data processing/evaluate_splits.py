# evaluate_splits.py - run a model across evaluation splits, build the results table
# and the cross-generator generalisation heatmap.
# Uses the split functions in clean.py; Random Forest is the reference model.

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score, roc_auc_score,
)

import clean  # add_random_split, cross_dataset_split, leave_one_generator_out
import phrases
from features import PHRASE_COLUMNS, _words

META = {"id", "label", "generator", "domain", "dataset", "n_tokens", "split"}


def feature_cols(df):
    return [c for c in df.columns if c not in META]


def make_model():
    # a fresh, untrained model for every split so no split leaks into another
    return RandomForestClassifier(n_estimators=120, class_weight="balanced",
                                  n_jobs=-1, random_state=42)


def train_eval(df, cols):
    # every split function only rewrites the 'split' column, so training/testing is the same code
    tr, te = df[df["split"] == "train"], df[df["split"] == "test"]
    if len(tr) == 0 or len(te) == 0 or tr["label"].nunique() < 2:
        return None
    Xtr = tr[cols].replace([np.inf, -np.inf], np.nan).fillna(0.0).to_numpy()
    Xte = te[cols].replace([np.inf, -np.inf], np.nan).fillna(0.0).to_numpy()
    ytr, yte = tr["label"].to_numpy(), te["label"].to_numpy()
    m = make_model().fit(Xtr, ytr)
    p = m.predict_proba(Xte)[:, 1]
    pred = (p >= 0.5).astype(int)
    return {
        "n_train": len(tr), "n_test": len(te),
        "accuracy": accuracy_score(yte, pred),
        "precision": precision_score(yte, pred, zero_division=0),
        # recall on AI = share of machine text that was caught (the key number on hard splits)
        "recall": recall_score(yte, pred, zero_division=0),
        "f1": f1_score(yte, pred, zero_division=0),
        "roc_auc": roc_auc_score(yte, p) if len(np.unique(yte)) == 2 else float("nan"),
    }


_TEXTS = {}


def fair_phrases(df):
    # the phrase lists are learned from training texts: for each split, re-learn them from THAT
    # split's train rows only, so the held-out generator / dataset never shapes its own test features
    if not _TEXTS or not set(PHRASE_COLUMNS) <= set(df.columns):
        return df
    tr = df[df["split"] == "train"]
    lex, _ = phrases.fit_lexicon(tr.assign(text=tr["id"].map(_TEXTS)))
    df = df.copy()
    df[PHRASE_COLUMNS] = pd.DataFrame([phrases.phrase_features(_words(str(_TEXTS[i])), lex)
                                       for i in df["id"]], index=df.index)[PHRASE_COLUMNS]
    return df


def run_all(df, cols, out_csv, heatmap_png, min_gen=1000, top_k=8):
    rows = []

    # 1) in-distribution baseline
    r = train_eval(clean.add_random_split(df), cols)
    if r:
        rows.append({"split": "random", **r})

    # 2) domain shift: learn from essays only, test on Q&A answers
    if df["dataset"].nunique() > 1:
        r = train_eval(fair_phrases(clean.cross_dataset_split(df, train_on="daigt_v2")), cols)
        if r:
            rows.append({"split": "cross_dataset(train=daigt,test=hc3)", **r})

    # 3) unseen model: hide one generator from training, test on it (only generators big enough to test fairly)
    ai_gen = df[df["label"] == 1]["generator"].value_counts()
    gens = list(ai_gen[ai_gen >= min_gen].index[:top_k])
    logo = {}
    for g in gens:
        r = train_eval(fair_phrases(clean.leave_one_generator_out(df, g)), cols)
        if r:
            logo[g] = r
            rows.append({"split": f"LOGO:{g}", **r})

    tab = pd.DataFrame(rows).set_index("split")
    Path(out_csv).parent.mkdir(parents=True, exist_ok=True)
    tab.to_csv(out_csv)

    # small datasets may have no generator big enough to hold out -> skip the heatmap
    if not logo:
        print(f"[heatmap] no generator has >= {min_gen} AI rows; heatmap skipped")
        return tab, pd.DataFrame()

    # heatmap reuses the leave-one-generator-out fits above (no second round of training)
    heat = (pd.DataFrame([{"held_out_generator": g, "recall_on_unseen": m["recall"],
                           "f1": m["f1"], "n_test": m["n_test"]} for g, m in logo.items()])
            .sort_values("recall_on_unseen"))
    Path(heatmap_png).parent.mkdir(parents=True, exist_ok=True)
    heat.to_csv(Path(heatmap_png).with_suffix(".csv"), index=False)
    _draw_heatmap(heat, heatmap_png)
    return tab, heat


def _draw_heatmap(heat, out_png):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        vals = heat["recall_on_unseen"].to_numpy().reshape(-1, 1)
        fig, ax = plt.subplots(figsize=(3.4, 0.5 * len(heat) + 1))
        im = ax.imshow(vals, cmap="RdYlGn", vmin=0, vmax=1, aspect="auto")
        ax.set_yticks(range(len(heat)))
        ax.set_yticklabels(heat["held_out_generator"], fontsize=8)
        ax.set_xticks([0]); ax.set_xticklabels(["recall on unseen"], fontsize=8)
        for i, v in enumerate(heat["recall_on_unseen"]):
            ax.text(0, i, f"{v:.2f}", ha="center", va="center", fontsize=8)
        ax.set_title("Cross-generator generalisation", fontsize=9)
        fig.colorbar(im, ax=ax, shrink=0.7)
        fig.savefig(out_png, dpi=150, bbox_inches="tight")
        plt.close(fig)
    except Exception as e:
        print(f"[heatmap] matplotlib unavailable ({e}); CSV saved only")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Evaluate across splits + cross-generator heatmap.")
    ap.add_argument("--features", default="data/features.csv")
    ap.add_argument("--text", default="data/unified_clean.csv", help="texts, to re-learn phrase lists per split")
    ap.add_argument("--out", default="data/split_results.csv")
    ap.add_argument("--heatmap", default="figures/cross_generator_heatmap.png")
    args = ap.parse_args()

    df = pd.read_csv(args.features)
    if set(PHRASE_COLUMNS) <= set(df.columns) and Path(args.text).exists():
        t = pd.read_csv(args.text, usecols=["id", "text"])
        _TEXTS.update(zip(t["id"], t["text"]))
    tab, heat = run_all(df, feature_cols(df), args.out, args.heatmap)
    print("=== results across splits ===")
    print(tab.round(4).to_string())
    print("\n=== cross-generator generalisation (recall on unseen generator) ===")
    print(heat.round(4).to_string(index=False))
    print(f"\nsaved: {args.out} and {args.heatmap}(.csv)")
