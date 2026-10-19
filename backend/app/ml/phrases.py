# phrase-rate features from the lexicon fitted on the A2 training split

from __future__ import annotations

import json
from pathlib import Path

LEXICON_PATH = Path(__file__).resolve().parents[2] / "models" / "phrase_lexicon.json"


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
