# turns cleaned text into the result: split sentences -> score each sentence (sentence model) and the
# whole text (document model) -> 95% range by resampling -> verdict from that range

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from . import features as feat

# a sentence = text up to . ! ? (plus closing quotes/brackets) or a line break
_SENT = re.compile(r"[^.!?\n]+(?:[.!?]+[\"'”’)\]]*|\n|$)")
MIN_TOKENS = 25  # shortest text kept in training; below this the score is unreliable
WINDOW = 3       # sentences per scoring window (sentence + one neighbour each side)


def split_sentences(text):
    spans = []
    for m in _SENT.finditer(text):
        s = m.group().strip()
        if len(re.findall(r"[A-Za-z]", s)) >= 2:  # skip stray punctuation / bullets
            start = m.start() + (len(m.group()) - len(m.group().lstrip()))
            spans.append((start, start + len(s), s))
    return spans


def _proba(bundle, texts):
    # one feature row per text, one batched predict call (much faster than row by row)
    X = pd.DataFrame([feat.extract_features(t) for t in texts])
    X = X.reindex(columns=bundle["feature_cols"], fill_value=0.0)
    # inf/NaN only appear on degenerate texts (e.g. one sentence) -> neutral 0, same as training
    X = X.replace([np.inf, -np.inf], np.nan).fillna(0.0).to_numpy(dtype=np.float32)
    return bundle["model"].predict_proba(X)[:, 1]


def windows_for(sents):
    # every sentence gets a fixed-size window (shifted at the edges) - the size the sentence model was trained on
    n = len(sents)
    return [" ".join(sents[min(max(i - WINDOW // 2, 0), max(n - WINDOW, 0)):][:WINDOW]) for i in range(n)]


def score_text(text, bundle, sent_bundle=None, combine="blend", n_boot=200, seed=0):
    text = str(text)
    spans = split_sentences(text)
    sents = [s for _, _, s in spans]
    n = len(sents)
    doc_p = float(_proba(bundle, [text])[0])
    # fall back to the document model if no sentence model was trained (less reliable on short windows)
    sent_p = _proba(sent_bundle or bundle, windows_for(sents)) if n else np.array([doc_p])
    rng = np.random.default_rng(seed)

    # how the sentence scores become one document score (compared in sentence_experiment.py)
    if combine == "doc":
        est, dist = doc_p, np.array([doc_p])
        if n >= 5 and n_boot:
            # re-score random 80% subsets of the sentences WITHOUT replacement:
            # repeated sentences would fake a low type-token ratio and distort the score
            keep = max(3, int(0.8 * n))
            subs = [" ".join(sents[j] for j in sorted(rng.choice(n, keep, replace=False))) for _ in range(n_boot)]
            dist = _proba(bundle, subs)
    else:
        # the app uses "blend": the average of the document score and the mean sentence score
        # bootstrap the mean sentence score: a passage whose sentences disagree gets a wide range
        means = sent_p[rng.integers(0, len(sent_p), (max(n_boot, 1), len(sent_p)))].mean(axis=1)
        s_mean = float(sent_p.mean())
        est, dist = (s_mean, means) if combine == "mean" else ((doc_p + s_mean) / 2, (doc_p + means) / 2)
    lo, hi = (float(v) for v in np.percentile(dist, [2.5, 97.5]))
    lo, hi = min(lo, est), max(hi, est)   # keep the estimate inside its own range

    # decided on the whole range, not the single score: only a range entirely on one side of the threshold
    # gives a firm verdict, so a borderline text says Uncertain instead of guessing
    t = bundle.get("threshold", 0.5)
    verdict = "likely AI" if lo >= t else "likely human" if hi < t else "uncertain"
    n_tokens = len(text.split())
    return {
        "model": bundle.get("name", "?"), "combine": combine,
        "doc_prob": est, "ci_low": lo, "ci_high": hi, "verdict": verdict,
        "doc_model_prob": doc_p, "mean_sentence_prob": float(sent_p.mean()),
        "n_sentences": n, "n_tokens": n_tokens,
        "short_text_warning": n_tokens < MIN_TOKENS,
        "sentences": [{"start": a, "end": b, "text": s, "prob": float(p)}
                      for (a, b, s), p in zip(spans, sent_p)],
    }
