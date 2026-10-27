# build_hard_set.py - build the adversarial hard set and measure robustness.
# Perturbs AI test texts, re-extracts features, and reports how much recall drops.

from __future__ import annotations

import argparse
import random
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import recall_score

import attacks           # char_attack, paraphrase_attack
import clean             # normalise_text (used as the defence)
import features as feat  # build_feature_table

META = {"id", "label", "generator", "domain", "dataset", "n_tokens", "split"}


def train_reference(features_csv):
    # train once on the clean training split; the attacks only ever touch test texts
    df = pd.read_csv(features_csv)
    cols = [c for c in df.columns if c not in META]
    tr = df[df["split"] == "train"]
    X = tr[cols].replace([np.inf, -np.inf], np.nan).fillna(0.0).to_numpy()
    model = RandomForestClassifier(n_estimators=150, class_weight="balanced",
                                   n_jobs=-1, random_state=42).fit(X, tr["label"].to_numpy())
    return model, cols


def recall_on(texts, model, cols):
    # features must be re-extracted from the perturbed text - that is where the attack bites
    ft = feat.build_feature_table(pd.DataFrame({"text": texts, "label": 1}), use_lm=False)
    X = ft.reindex(columns=cols, fill_value=0.0).replace([np.inf, -np.inf], np.nan).fillna(0.0).to_numpy()
    pred = model.predict(X)
    # every text is AI, so recall = share still detected as AI after the attack
    return recall_score(np.ones(len(pred)), pred, zero_division=0)


def main():
    ap = argparse.ArgumentParser(description="Adversarial hard set + robustness.")
    ap.add_argument("--clean", default="data/unified_clean.csv")
    ap.add_argument("--features", default="data/features.csv")
    ap.add_argument("--sample", type=int, default=2000, help="AI test texts to attack")
    ap.add_argument("--save", default="data/hard_set.csv")
    args = ap.parse_args()

    model, cols = train_reference(args.features)

    data = pd.read_csv(args.clean)
    ai_test = data[(data["label"] == 1) & (data["split"] == "test")]
    if len(ai_test) > args.sample:
        ai_test = ai_test.sample(args.sample, random_state=42)
    texts = ai_test["text"].astype(str).tolist()
    print(f"attacking {len(texts)} AI test texts")

    rng = random.Random(0)
    variants = {
        "original": texts,
        # character attack: homoglyphs + zero-width chars (invisible to a reader)
        "char_attack": [attacks.char_attack(t, rate=0.05, seed=rng.randint(0, 10**6)) for t in texts],
        # word attack: synonym swaps + sentence reordering
        "paraphrase_attack": [attacks.paraphrase_attack(t, swap_rate=0.3, seed=rng.randint(0, 10**6)) for t in texts],
    }
    # defence check: does our own cleaning step undo the character attack?
    variants["char_attack+normalise"] = [clean.normalise_text(t) for t in variants["char_attack"]]

    res = pd.DataFrame([{"variant": k, "recall": recall_on(v, model, cols)}
                        for k, v in variants.items()]).set_index("variant")
    print("\n=== robustness (recall on AI text; lower = attack evaded detection) ===")
    print(res.round(4).to_string())

    # save the perturbed set so it can be reused as a hard test set
    hard = ai_test.copy()
    hard["text"] = variants["paraphrase_attack"]
    hard["id"] = hard["id"].astype(str) + "_atk"
    Path(args.save).parent.mkdir(parents=True, exist_ok=True)
    hard.to_csv(args.save, index=False)
    print(f"\nsaved hard set to {args.save}")


if __name__ == "__main__":
    main()
