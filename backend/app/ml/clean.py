# text normalisation shared with training (A2 clean.py), so prediction sees text the same way

from __future__ import annotations

import re
import unicodedata

# invisible / bidi control characters used to smuggle edits into text
_ZERO_WIDTH = dict.fromkeys(map(ord, [
    "​", "‌", "‍", "⁠", "﻿",
    "‪", "‫", "‬", "‭", "‮",
]), None)


def normalise_text(text: str) -> str:
    text = str(text)
    text = unicodedata.normalize("NFKC", text)      # fold compatibility forms
    text = text.translate(_ZERO_WIDTH)              # drop invisible characters
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)             # collapse spaces/tabs
    text = re.sub(r"\n{3,}", "\n\n", text)          # cap blank-line runs
    return text.strip()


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
