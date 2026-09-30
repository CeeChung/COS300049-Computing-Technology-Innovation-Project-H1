# scoring.py - P3: sentence-level scores + one document score with a confidence range.
# This is the behaviour the brief asks for: score each sentence, colour the passage,
# give an overall estimate together with a confidence range.
#
#   sentence score : a window model scores the sentence plus its neighbours, because style
#                    features such as burstiness need more than one sentence (sentence_model.py)
#   document score : doc-model probability, mean sentence score, or their blend (default)
#   confidence     : bootstrap over the sentences -> 2.5-97.5 percentiles of the document score

from __future__ import annotations

import html
import re

import numpy as np
import pandas as pd

import common as C
import features as feat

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
    X = C.to_matrix(X.reindex(columns=bundle["feature_cols"], fill_value=0.0), bundle["feature_cols"])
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
        # bootstrap the mean sentence score: a passage whose sentences disagree gets a wide range
        means = sent_p[rng.integers(0, len(sent_p), (max(n_boot, 1), len(sent_p)))].mean(axis=1)
        s_mean = float(sent_p.mean())
        est, dist = (s_mean, means) if combine == "mean" else ((doc_p + s_mean) / 2, (doc_p + means) / 2)
    lo, hi = (float(v) for v in np.percentile(dist, [2.5, 97.5]))
    lo, hi = min(lo, est), max(hi, est)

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


def _colour(p):
    # blue (human) -> light grey (unsure) -> orange (AI), same meaning as the report figures
    lo, mid, hi = np.array([42, 120, 214]), np.array([240, 239, 236]), np.array([235, 104, 52])
    c = mid + (hi - mid) * (2 * p - 1) if p >= 0.5 else mid + (lo - mid) * (1 - 2 * p)
    return "rgba({},{},{},0.55)".format(*c.astype(int))


def to_html(text, result, title="AI-generated content check"):
    parts, pos = [], 0
    for s in result["sentences"]:
        parts.append(html.escape(text[pos:s["start"]]).replace("\n", "<br>"))
        parts.append(f'<span style="background:{_colour(s["prob"])};border-radius:3px;padding:1px 2px" '
                     f'title="P(AI) = {s["prob"]:.2f}">{html.escape(text[s["start"]:s["end"]])}</span>')
        pos = s["end"]
    parts.append(html.escape(text[pos:]).replace("\n", "<br>"))
    r = result
    warn = ("<p style='color:#b00'>Text is shorter than the training minimum "
            f"({MIN_TOKENS} words) - treat the score as unreliable.</p>") if r["short_text_warning"] else ""
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>{html.escape(title)}</title></head>
<body style="font-family:system-ui,sans-serif;max-width:760px;margin:32px auto;padding:0 16px;color:#0b0b0b">
<h2 style="margin-bottom:4px">{html.escape(title)}</h2>
<p style="font-size:18px;margin:6px 0"><b>{r['doc_prob']:.0%}</b> likely AI-generated
 &nbsp;<span style="color:#52514e">(95% range {r['ci_low']:.0%} - {r['ci_high']:.0%}, verdict: <b>{r['verdict']}</b>)</span></p>
<p style="color:#52514e;font-size:13px">{r['n_sentences']} sentences, {r['n_tokens']} words, model: {html.escape(r['model'])}.
 Colour: <span style="background:{_colour(0.05)}">human-like</span>
 <span style="background:{_colour(0.5)}">unsure</span>
 <span style="background:{_colour(0.95)}">AI-like</span> (hover a sentence for its score)</p>{warn}
<div style="line-height:1.9;font-size:15px">{''.join(parts)}</div></body></html>"""
