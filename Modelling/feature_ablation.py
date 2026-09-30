# feature_ablation.py - P2: is the over-used-phrase feature worth adding?
# Same split, same models, only the feature set changes: 18 style features vs 18 + 2 phrase features.
# The cross-dataset column refits the phrase lists on DAIGT only, so no HC3 knowledge leaks into
# a test that is meant to be unseen (the brief: justify a feature, don't find it by trial and error).
#
# run from the repo root:  python "Modelling/my model/feature_ablation.py"

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import common as C
import phrases
from features import FEATURE_COLUMNS, PHRASE_COLUMNS, _words
import train_models as TM

MODELS = {"logreg": {"C": 1.0}, "xgboost": {"max_depth": 6, "n_estimators": 800}}


def phrase_block(texts, lex):
    return pd.DataFrame([phrases.phrase_features(_words(str(t)), lex) for t in texts])


def score_split(name, params, tr, te, cols):
    m, _ = TM.fit(name, params, C.to_matrix(tr, cols), tr["label"].to_numpy())
    return C.scores(te["label"].to_numpy(), m.predict_proba(C.to_matrix(te, cols))[:, 1])


def main():
    ap = argparse.ArgumentParser(description="Ablation: with vs without phrase features.")
    ap.add_argument("--features", default="data/features.csv")
    ap.add_argument("--text", default="data/unified_clean.csv")
    ap.add_argument("--out", default="models/feature_ablation.csv")
    args = ap.parse_args()

    feat = pd.read_csv(args.features)
    if not set(PHRASE_COLUMNS) <= set(feat.columns):
        raise SystemExit("features.csv has no phrase columns - re-run the pipeline first")
    text = pd.read_csv(args.text, usecols=["id", "text"])
    sets = {"18 style features": FEATURE_COLUMNS, "18 + 2 phrase features": FEATURE_COLUMNS + PHRASE_COLUMNS}

    # cross-dataset version of the phrase features: lexicon learned from DAIGT only
    df = feat.merge(text, on="id")
    daigt_train = df[(df.dataset == "daigt_v2") & (df.split == "train")]
    lex_d, _ = phrases.fit_lexicon(daigt_train)
    xd = df.copy()
    xd[PHRASE_COLUMNS] = phrase_block(xd["text"], lex_d).to_numpy()

    rows = []
    for model, params in MODELS.items():
        for set_name, cols in sets.items():
            r_in = score_split(model, params, feat[feat.split == "train"], feat[feat.split == "test"], cols)
            r_xd = score_split(model, params, xd[xd.dataset == "daigt_v2"], xd[xd.dataset != "daigt_v2"], cols)
            rows.append({"model": model, "features": set_name, "test_f1": r_in["f1"], "test_auc": r_in["roc_auc"],
                         "cross_dataset_f1": r_xd["f1"], "cross_dataset_auc": r_xd["roc_auc"]})
            print(rows[-1])
    res = pd.DataFrame(rows)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    res.round(4).to_csv(args.out, index=False)
    print("\n" + res.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
