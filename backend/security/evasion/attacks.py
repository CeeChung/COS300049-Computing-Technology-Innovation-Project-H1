#build an adversarial hard set by perturbing AI texts (char + paraphrase).
from __future__ import annotations

import random
import re
from typing import Callable

RATES = (0.05, 0.10, 0.20, 0.40)

# look-alike letters: identical to a reader, but different characters to a tokenizer
# Cyrillic unicode similar to Latin
_CYRILLIC = {
    "a": "\u0430", "c": "\u0441", "e": "\u0435", "o": "\u043e", "p": "\u0440",
    "x": "\u0445", "y": "\u0443", "i": "\u0456", "j": "\u0458", "s": "\u0455",
    "A": "\u0410", "B": "\u0412", "C": "\u0421", "E": "\u0415", "H": "\u041d",
    "I": "\u0406", "J": "\u0408", "K": "\u041a", "M": "\u041c", "O": "\u041e",
    "P": "\u0420", "S": "\u0405", "T": "\u0422", "X": "\u0425", "Y": "\u04ae",
}

# Greek unicode symbols similar to Latin
_GREEK = {
    "a": "\u03b1", "i": "\u03b9", "k": "\u03ba", "o": "\u03bf", "p": "\u03c1",
    "u": "\u03c5", "v": "\u03bd", "x": "\u03c7", "A": "\u0391", "B": "\u0392",
    "E": "\u0395", "H": "\u0397", "I": "\u0399", "K": "\u039a", "M": "\u039c",
    "N": "\u039d", "O": "\u039f", "P": "\u03a1",  "T": "\u03a4", "X": "\u03a7",
    "Y": "\u03a5", "Z": "\u0396",
}

# look-alikes from scripts the defence's table does not cover (Armenian and Cherokee), kept out of
# the defence on purpose: an attacker who adapts to the defence would pick letters like these
_UNSEEN = {
    "o": "\u0585", "u": "\u057d", "n": "\u0578", "h": "\u0570", "q": "\u0566", "g": "\u0581",
    "A": "\u13aa", "B": "\u13f4", "C": "\u13df", "E": "\u13ac", "H": "\u13bb", "J": "\u13ab",
    "K": "\u13e6", "M": "\u13b7", "P": "\u13e2", "S": "\u13da", "T": "\u13a2", "V": "\u13d9",
    "W": "\u13b3",
}

_ZERO_WIDTH = ["\u200b", "\u200c", "\u200d", "\u2060", "\ufeff"]

# BIDI control characters
_BIDI = [
    "\u200e", "\u200f", "\u202a", "\u202b", "\u202c", "\u202d",
    "\u202e", "\u2066", "\u2067", "\u2068", "\u2069", 
]

_UNUSUAL_SPACES = [
    "\u00a0", "\u2002", "\u2003", "\u2004", "\u2005", "\u2006", "\u2007",
    "\u2008", "\u2009", "\u200a", "\u202f", "\u205f", "\u3000",
]

_SYNONYMS = {
    "important": "significant", "however": "nevertheless", "many": "numerous",
    "use": "utilise", "show": "demonstrate", "help": "assist", "big": "large",
    "problem": "issue", "good": "beneficial", "think": "believe",
}


def _fullwidth(c: str) -> str | None:
    o = ord(c)
    if 0x21 <= o <= 0x7E:
        return chr(o + 0xFEE0)
    return None


def _pick(n_target: int, eligible: list[int], rng: random.Random) -> list[int]:
    return rng.sample(eligible, min(n_target, len(eligible)))


def _substitute(text: str, rate: float, rng: random.Random, fn: Callable[[str], str | None]):
    eligible = [i for i, c in enumerate(text) if fn(c) is not None]
    idx = set(_pick(round(rate * len(text)), eligible, rng))
    out = [fn(c) if i in idx else c for i, c in enumerate(text)]
    return "".join(out), len(idx)


def _insert(text: str, rate: float, rng: random.Random, chars: list[str]):
    n = round(rate * len(text))
    if n == 0 or not text:
        return text, 0

    positions = sorted(rng.choices(range(len(text) + 1), k=n))
    out, prev = [], 0
    for p in positions:
        out.append(text[prev:p])
        out.append(rng.choice(chars))
        prev = p
    out.append(text[prev:])
    return "".join(out), n


def cyrillic(text, rate, rng):
    return _substitute(text, rate, rng, _CYRILLIC.get)


def greek(text, rate, rng):
    return _substitute(text, rate, rng, _GREEK.get)


def unseen_lookalikes(text, rate, rng):
    return _substitute(text, rate, rng, _UNSEEN.get)


def fullwidth(text, rate, rng):
    return _substitute(text, rate, rng, _fullwidth)


def unusual_spaces(text, rate, rng):
    eligible = [i for i, c in enumerate(text) if c == " "]
    idx = _pick(round(rate * len(text)), eligible, rng)
    chars = list(text)
    for i in idx:
        chars[i] = rng.choice(_UNUSUAL_SPACES)
    return "".join(chars), len(idx)


def zero_width(text, rate, rng):
    return _insert(text, rate, rng, _ZERO_WIDTH)


def bidi(text, rate, rng):
    return _insert(text, rate, rng, _BIDI)


def mixed(text, rate, rng):
    # mix all attacks
    share = rate / 6
    total = 0
    for fn in (cyrillic, greek, fullwidth, unusual_spaces, zero_width, bidi):
        text, n = fn(text, share, rng)
        total += n
    return text, total

def paraphrase(text: str, swap_rate: float = 0.3, seed: int = 0) -> str:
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


ATTACKS: dict[str, Callable] = {
    "cyrillic": cyrillic,
    "greek": greek,
    "zero_width": zero_width,
    "bidi": bidi,
    "unusual_spaces": unusual_spaces,
    "fullwidth": fullwidth,
    "mixed": mixed,
    "unseen_lookalikes": unseen_lookalikes,
    "paraphrase": paraphrase,
}

# every character attack; built from ATTACKS so a name can never point at a missing function
DEFAULT_ATTACKS = [n for n in ATTACKS if n != "paraphrase"]


def apply_attack(name: str, text: str, rate: float, seed: int) -> tuple[str, int]:
    rng = random.Random(f"{seed}|{name}|{rate}|{text[:64]}")
    return ATTACKS[name](text, rate, rng)