# turn raw text into a numeric feature table.
# Feature groups: lexical/stylometric, syntactic rhythm, readability, phrase rates.

from __future__ import annotations

import re
from collections import Counter

import numpy as np

from . import phrases

try:
    import textstat
    _HAS_TEXTSTAT = True
except Exception:
    _HAS_TEXTSTAT = False

_STOPWORDS = set("""a an the and or but if while of to in on for with without
as at by from into about over under again further then once is are was were be
been being have has had do does did this that these those i you he she it we they
""".split())

_SENT_SPLIT = re.compile(r"[.!?]+(?:\s|$)")
_WORD = re.compile(r"[A-Za-z']+")


def _words(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def _sentences(text: str) -> list[str]:
    parts = [s.strip() for s in _SENT_SPLIT.split(text) if s.strip()]
    return parts or [text.strip()]


def lexical_features(text: str) -> dict:
    # vocabulary richness / repetition (AI text is smoother, more repetitive)
    w = _words(text)
    n = len(w)
    if n == 0:
        return {"ttr": 0, "hapax_ratio": 0, "yules_k": 0, "stopword_ratio": 0,
                "mean_word_len": 0, "uppercase_ratio": 0}

    counts = Counter(w)
    hapax = sum(1 for c in counts.values() if c == 1)   # words used once

    m1 = n
    m2 = sum(freq * freq for freq in counts.values())
    yules_k = 1e4 * (m2 - m1) / (m1 * m1) if m1 else 0.0   # vocab repetition

    return {
        "ttr": len(counts) / n,
        "hapax_ratio": hapax / n,
        "yules_k": yules_k,
        "stopword_ratio": sum(1 for x in w if x in _STOPWORDS) / n,
        "mean_word_len": float(np.mean([len(x) for x in w])),
        "uppercase_ratio": sum(1 for ch in text if ch.isupper()) / max(len(text), 1),
    }


def rhythm_features(text: str) -> dict:
    # sentence-length variation (burstiness): humans vary more, LLMs are steadier
    sents = _sentences(text)
    lens = [len(_words(s)) for s in sents]
    lens = [x for x in lens if x > 0] or [0]
    mean_len = float(np.mean(lens))
    std_len = float(np.std(lens))

    n_chars = max(len(text), 1)
    return {
        "n_sentences": len(sents),
        "sent_len_mean": mean_len,
        "sent_len_std": std_len,
        # coefficient of variation = burstiness; dividing by the mean makes long and short texts comparable
        "sent_len_cv": (std_len / mean_len) if mean_len else 0.0,
        "comma_ratio": text.count(",") / n_chars,
        "semicolon_ratio": text.count(";") / n_chars,
        "exclaim_ratio": text.count("!") / n_chars,
        "question_ratio": text.count("?") / n_chars,
    }


def readability_features(text: str) -> dict:
    global _HAS_TEXTSTAT
    if _HAS_TEXTSTAT and text.strip():
        try:
            return {
                "flesch_reading_ease": textstat.flesch_reading_ease(text),
                "gunning_fog": textstat.gunning_fog(text),
                "smog_index": textstat.smog_index(text),
                "avg_syllables_per_word": textstat.avg_syllables_per_word(text),
            }
        except Exception:
            _HAS_TEXTSTAT = False   # disable after first failure, use fallback
    # fallback syllable proxy (vowel groups per word)
    w = _words(text)
    syl = [max(1, len(re.findall(r"[aeiouy]+", x))) for x in w] or [0]
    return {
        "flesch_reading_ease": 0.0,
        "gunning_fog": 0.0,
        "smog_index": 0.0,
        "avg_syllables_per_word": float(np.mean(syl)),
    }


_LEXICON = {"loaded": False, "lex": None}


def set_lexicon(lex) -> None:
    # used by run_pipeline right after fitting, so features use the fresh phrase lists
    _LEXICON.update(loaded=True, lex=lex)


def _lexicon():
    # lazy load of data/phrase_lexicon.json; without it the phrase features are simply skipped
    if not _LEXICON["loaded"]:
        set_lexicon(phrases.load_lexicon())
    return _LEXICON["lex"]


def extract_features(text: str) -> dict:
    text = str(text)
    feats = {}
    feats.update(lexical_features(text))
    feats.update(rhythm_features(text))
    feats.update(readability_features(text))
    lex = _lexicon()
    if lex:
        feats.update(phrases.phrase_features(_words(text), lex))
    return feats


FEATURE_COLUMNS = [
    "ttr", "hapax_ratio", "yules_k", "stopword_ratio", "mean_word_len",
    "uppercase_ratio", "n_sentences", "sent_len_mean", "sent_len_std",
    "sent_len_cv", "comma_ratio", "semicolon_ratio", "exclaim_ratio",
    "question_ratio", "flesch_reading_ease", "gunning_fog", "smog_index",
    "avg_syllables_per_word",
]
PHRASE_COLUMNS = ["ai_phrase_rate", "human_phrase_rate"]  # learned lexicon (phrases.py)
