#build an adversarial hard set by perturbing AI texts (char + paraphrase).

from __future__ import annotations

import random
import re

# a few Latin -> lookalike (Cyrillic/Greek homoglyph) swaps
# look-alike Cyrillic letters: identical to a reader, but different characters to a tokenizer
_HOMOGLYPHS = {"a": "а", "e": "е", "o": "о", "p": "р",
               "c": "с", "x": "х", "y": "у"}
_ZERO_WIDTH = "​"


def char_attack(text: str, rate: float = 0.05, seed: int = 0) -> str:
    # swap some letters for homoglyphs and insert zero-width chars
    rng = random.Random(seed)
    out = []
    for ch in text:
        low = ch.lower()
        if low in _HOMOGLYPHS and rng.random() < rate:
            swapped = _HOMOGLYPHS[low]
            out.append(swapped.upper() if ch.isupper() else swapped)
        else:
            out.append(ch)
        if rng.random() < rate / 3:
            out.append(_ZERO_WIDTH)
    return "".join(out)


_SYNONYMS = {
    "important": "significant", "however": "nevertheless", "many": "numerous",
    "use": "utilise", "show": "demonstrate", "help": "assist", "big": "large",
    "problem": "issue", "good": "beneficial", "think": "believe",
}


def paraphrase_attack(text: str, swap_rate: float = 0.3, seed: int = 0) -> str:
    # swap known words for synonyms and lightly reorder adjacent sentences
    rng = random.Random(seed)

    def swap_word(w):
        key = re.sub(r"[^a-z]", "", w.lower())
        if key in _SYNONYMS and rng.random() < swap_rate:
            repl = _SYNONYMS[key]
            return repl.capitalize() if w[:1].isupper() else repl
        return w

    words = text.split()
    swapped = " ".join(swap_word(w) for w in words)

    sents = re.split(r"(?<=[.!?])\s+", swapped)
    i = 0
    while i + 1 < len(sents):
        if rng.random() < 0.2:
            sents[i], sents[i + 1] = sents[i + 1], sents[i]
        i += 2
    return " ".join(sents)


def build_hard_set(df, text_col="text", label_col="label",
                   attack="both", frac=1.0, seed=0):
    # perturb only AI rows (label==1); humans stay as the control
    import pandas as pd
    rng = random.Random(seed)
    ai = df[df[label_col] == 1]
    if frac < 1.0:
        ai = ai.sample(frac=frac, random_state=seed)

    rows = []
    for _, r in ai.iterrows():
        t = str(r[text_col])
        if attack in ("char", "both"):
            t = char_attack(t, seed=rng.randint(0, 10**6))
        if attack in ("paraphrase", "both"):
            t = paraphrase_attack(t, seed=rng.randint(0, 10**6))
        new = r.copy()
        new[text_col] = t
        new["id"] = str(r["id"]) + f"_atk_{attack}"
        new["generator"] = str(r["generator"]) + f"+{attack}"
        rows.append(new)
    return pd.DataFrame(rows).reset_index(drop=True)


if __name__ == "__main__":
    sample = ("This is an important example. It will show many things. "
              "However, we think it is good.")
    print("original  :", sample)
    print("char       :", char_attack(sample, rate=0.2, seed=1))
    print("paraphrase :", paraphrase_attack(sample, swap_rate=1.0, seed=1))
