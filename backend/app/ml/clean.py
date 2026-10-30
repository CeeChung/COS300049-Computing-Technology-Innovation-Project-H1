# text normalisation shared with training (A2 clean.py), so prediction sees text the same way
# 2.8 defence: undo look-alike letters and hidden characters before the text reaches the model

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from .confusables import LOOKALIKES

# default-ignorable characters that are not format (Cf) characters: they draw nothing on screen
_IGNORABLE_EXTRA = re.compile(
    "[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u3164\ufe00-\ufe0f\uffa0\U000e0100-\U000e01ef]")

# the ones an attacker uses on purpose; soft hyphens, a leading BOM or a stray emoji joiner are common
# in genuine copied text, so they are removed but not counted towards the warning
_SUSPICIOUS = set("\u200b\u200c\u2060\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")

_WORD = re.compile(r"[^\W\d_]+")       # a run of letters in any script
WARN_AT = 3                            # changed characters before the user is warned


@lru_cache(maxsize=4096)  # the same few letters repeat, so remember each answer
def _is_latin(ch: str) -> bool:
    return ch.isascii() or "LATIN" in unicodedata.name(ch, "")


def _remove_hidden(text: str) -> tuple[str, int]:
    # drops every character that draws nothing: format (Cf) characters, which include zero-width and
    # bidi controls, plus the other default-ignorables; returns how many suspicious ones were found
    suspicious = sum(ch in _SUSPICIOUS for ch in text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    return _IGNORABLE_EXTRA.sub("", text), suspicious


def _map_lookalikes(text: str) -> tuple[str, int]:
    # maps Cyrillic and Greek look-alike letters back to Latin, but only where they are disguising English:
    # 1. inside a word that also has Latin letters ("p\u0430per" with a Cyrillic a)
    # 2. a whole word made only of look-alikes, when the text is otherwise written in Latin letters
    # genuine Russian or Greek words use letters that have no Latin twin, so they are left alone
    letters = [ch for ch in text if ch.isalpha()]
    latin = sum(_is_latin(ch) for ch in letters)
    foreign = sum(1 for ch in letters if not _is_latin(ch) and ch not in LOOKALIKES)
    # 90% Latin letters = an English text, so a whole look-alike word in it is a disguise, not a foreign word
    mostly_latin = latin and latin / (latin + foreign) >= 0.9
    changed = 0

    def fix(match):
        nonlocal changed
        word = match.group()
        hits = [ch in LOOKALIKES for ch in word]
        if not any(hits):
            return word
        has_latin = any(_is_latin(ch) for ch in word)
        if has_latin or (all(hits) and mostly_latin):
            changed += sum(hits)
            return "".join(LOOKALIKES.get(ch, ch) for ch in word)
        return word

    return _WORD.sub(fix, text), changed


def normalise_with_report(text: str) -> tuple[str, int]:
    # same cleaning as normalise_text, plus how many obfuscated characters were undone
    text = unicodedata.normalize("NFKC", str(text))  # fold fullwidth letters and odd spaces
    hidden = swapped = 0
    if not text.isascii():                            # plain English has nothing to undo, skip the slow part
        text, hidden = _remove_hidden(text)           # drop invisible characters
        text = "".join(" " if unicodedata.category(ch) == "Zs" else ch for ch in text)  # any space -> " "
        text, swapped = _map_lookalikes(text)         # look-alike letters -> Latin
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)               # collapse spaces/tabs
    text = re.sub(r"\n{3,}", "\n\n", text)            # cap blank-line runs
    return text.strip(), hidden + swapped


def normalise_text(text: str) -> str:
    return normalise_with_report(text)[0]


# personal / identifying strings (Wk 4: anonymise before modelling). They are swapped for a
# placeholder word, so "has a link" survives but a long URL can't inflate word-length features.
_URL = re.compile(r"(?:https?://|www\.)\S+", re.I)
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_IP = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


def mask_pii(text: str) -> tuple[str, int]:
    n = 0
    for pat, token in ((_URL, "URL"), (_EMAIL, "EMAIL"), (_IP, "IPADDR")):
        text, k = pat.subn(token, text)
        n += k
    return text, n
