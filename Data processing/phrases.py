# phrases.py - learn which words and two-word phrases each class over-uses, then turn that
# into two features. Answers the Week 4 question "which phrases do models over-use?".
#   1) count, per dataset and per class, how many documents contain each phrase (document
#      frequency, so one long essay cannot dominate)
#   2) score each phrase with the log-odds ratio + informative Dirichlet prior (Monroe et al. 2008):
#      a z-score that stays stable for rare phrases instead of exploding like a raw ratio
#   3) keep only phrases that lean the SAME way in every dataset -> removes topic words
#      (e.g. "electoral" is common in one essay prompt) and keeps genuine style habits
# Fitted on the TRAIN split only, so val/test never influence the phrase lists.

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

LEXICON_PATH = Path(__file__).resolve().parents[1] / "data" / "phrase_lexicon.json"
PHRASE_COLUMNS = ["ai_phrase_rate", "human_phrase_rate"]
_PLACEHOLDERS = {"url", "email", "ipaddr"}  # masking tokens are not writing style


def _log_odds_z(y_a, y_b, prior):
    # z-score of the difference in log-odds between class a (AI) and class b (human)
    n_a, n_b, a0 = y_a.sum(), y_b.sum(), prior.sum()
    delta = (np.log((y_a + prior) / (n_a + a0 - y_a - prior))
             - np.log((y_b + prior) / (n_b + a0 - y_b - prior)))
    return delta / np.sqrt(1.0 / (y_a + prior) + 1.0 / (y_b + prior))


def fit_lexicon(train: pd.DataFrame, top_k: int = 150, min_df: int = 30, group_col: str = "dataset"):
    from sklearn.feature_extraction.text import CountVectorizer
    zs = []
    for g, part in train.groupby(group_col):
        # binary=True -> document frequency; same tokeniser idea as features.py (letters + apostrophes)
        vec = CountVectorizer(ngram_range=(1, 2), binary=True, lowercase=True,
                              token_pattern=r"[A-Za-z']+", min_df=min_df)
        X = vec.fit_transform(part["text"].astype(str))
        y = part["label"].to_numpy()
        y_ai = np.asarray(X[y == 1].sum(axis=0)).ravel().astype(float)
        y_hu = np.asarray(X[y == 0].sum(axis=0)).ravel().astype(float)
        prior = 0.01 * (y_ai + y_hu) + 0.01        # prior proportional to overall frequency
        zs.append(pd.Series(_log_odds_z(y_ai, y_hu, prior), index=vec.get_feature_names_out(), name=g))
    z = pd.concat(zs, axis=1, join="inner")        # phrase must be frequent in every dataset
    z = z[~z.index.to_series().str.split().map(lambda t: any(w in _PLACEHOLDERS for w in t))]
    same_sign = np.sign(z).nunique(axis=1) == 1
    # strength = the WEAKEST dataset's evidence, so a phrase must lean the same way everywhere
    score = z.abs().min(axis=1) * np.sign(z.iloc[:, 0])
    score = score[same_sign]
    ai = score.sort_values(ascending=False).head(top_k)
    hu = score.sort_values().head(top_k)
    table = pd.concat([z.loc[ai.index].assign(side="AI"), z.loc[hu.index].assign(side="human")])
    lex = {"ai": list(ai.index), "human": list(hu.index),
           "meta": {"method": "log-odds z, informative Dirichlet prior; min |z| across datasets",
                    "fit_rows": int(len(train)), "top_k": top_k, "min_df": min_df}}
    return lex, table


def save_lexicon(lex, path=LEXICON_PATH):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(lex, indent=1), encoding="utf-8")


def load_lexicon(path=LEXICON_PATH):
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def phrase_features(words: list[str], lex) -> dict:
    # rate per 100 words; a bigram hit counts once, like a unigram hit
    n = max(len(words), 1)
    ai, hu = set(lex["ai"]), set(lex["human"])
    grams = words + [f"{a} {b}" for a, b in zip(words, words[1:])]
    return {"ai_phrase_rate": 100.0 * sum(g in ai for g in grams) / n,
            "human_phrase_rate": 100.0 * sum(g in hu for g in grams) / n}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Fit the over-used-phrase lexicon on the train split.")
    ap.add_argument("--inp", default="data/unified_clean.csv")
    ap.add_argument("--table", default="data/phrase_table.csv")
    args = ap.parse_args()
    df = pd.read_csv(args.inp, usecols=["text", "label", "split", "dataset"])
    lex, table = fit_lexicon(df[df["split"] == "train"])
    save_lexicon(lex)
    table.round(2).to_csv(args.table)
    print("top AI phrases   :", ", ".join(lex["ai"][:25]))
    print("top human phrases:", ", ".join(lex["human"][:25]))
    print(f"saved {LEXICON_PATH} and {args.table}")
