# normalise text, remove duplicates, filter short rows, and build splits.

from __future__ import annotations

import re
import unicodedata
import zlib

import numpy as np
import pandas as pd

try:
    from datasketch import MinHash, MinHashLSH
    _HAS_DATASKETCH = True
except Exception:
    _HAS_DATASKETCH = False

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


def _shingles(text: str, k: int = 5) -> set[str]:
    # overlapping windows of k words for near-duplicate comparison
    words = text.lower().split()
    if len(words) < k:
        return {" ".join(words)}
    return {" ".join(words[i:i + k]) for i in range(len(words) - k + 1)}


def near_dup_mask(texts: list[str], threshold: float = 0.8,
                  num_perm: int = 64) -> np.ndarray:
    # True = keep, False = drop as a near-duplicate (keeps the first occurrence)
    n = len(texts)
    keep = np.ones(n, dtype=bool)

    if not _HAS_DATASKETCH:
        # fallback: exact normalised-string dedup
        seen = set()
        for i, t in enumerate(texts):
            key = " ".join(t.lower().split())
            if key in seen:
                keep[i] = False
            else:
                seen.add(key)
        return keep

    # MinHash compresses each text's shingle set into a short signature; LSH groups similar
    # signatures so we only compare likely matches (near-linear time, not all pairs).
    lsh = MinHashLSH(threshold=threshold, num_perm=num_perm)
    for i, t in enumerate(texts):
        m = MinHash(num_perm=num_perm)
        for sh in _shingles(t):
            m.update(sh.encode("utf-8"))
        # a similar text was already kept -> this one is a near-duplicate
        if lsh.query(m):
            keep[i] = False
        else:
            lsh.insert(str(i), m)
    return keep


def clean_frame(df: pd.DataFrame, min_tokens: int = 25,
                dedup_threshold: float = 0.8) -> pd.DataFrame:
    start = len(df)
    df = df.copy()

    # normalise first, so copies that differ only by invisible chars or spacing are caught as duplicates
    df["text"] = df["text"].map(normalise_text)

    df["n_tokens"] = df["text"].str.split().map(len)
    before = len(df)
    df = df[df["n_tokens"] >= min_tokens].reset_index(drop=True)
    dropped_short = before - len(df)

    before = len(df)
    df = df.drop_duplicates(subset=["text"]).reset_index(drop=True)
    dropped_exact = before - len(df)

    keep = near_dup_mask(df["text"].tolist(), threshold=dedup_threshold)
    dropped_near = int((~keep).sum())
    df = df[keep].reset_index(drop=True)

    # mask AFTER dedup so the kept rows (and therefore the splits) do not depend on masking
    masked = df["text"].map(mask_pii)
    df["text"] = masked.str[0]
    n_masked_rows = int((masked.str[1] > 0).sum())

    print("[clean] audit trail")
    print(f"  start rows        : {start:,}")
    print(f"  removed <{min_tokens} tokens: {dropped_short:,}")
    print(f"  removed exact dups : {dropped_exact:,}")
    print(f"  removed near dups  : {dropped_near:,}")
    print(f"  rows with masked URL/email/IP: {n_masked_rows:,}")
    print(f"  final rows         : {len(df):,}")
    return df


def add_random_split(df: pd.DataFrame, seed: int = 42,
                     frac=(0.7, 0.15, 0.15)) -> pd.DataFrame:
    # stratified by label so train/val/test keep the same human/AI ratio
    rng = np.random.default_rng(seed)
    df = df.copy()
    df["split"] = ""
    for label, grp in df.groupby("label"):
        idx = grp.index.to_numpy().copy()
        rng.shuffle(idx)
        n_tr = int(len(idx) * frac[0])
        n_va = int(len(idx) * frac[1])
        df.loc[idx[:n_tr], "split"] = "train"
        df.loc[idx[n_tr:n_tr + n_va], "split"] = "val"
        df.loc[idx[n_tr + n_va:], "split"] = "test"
    return df


def leave_one_generator_out(df: pd.DataFrame, held_out_generator: str) -> pd.DataFrame:
    # train on every generator except one; test on the held-out one (+ some humans)
    df = df.copy()
    df["split"] = "train"

    ai_test = (df["label"] == 1) & (df["generator"] == held_out_generator)
    df.loc[ai_test, "split"] = "test"

    # humans are not held out, so send ~30% of them (fixed by id hash) to test to keep both classes;
    # crc32 is stable across runs (Python's hash() is randomised per process)
    human = df[df["label"] == 0].index
    to_test = human[[zlib.crc32(str(i).encode()) % 10 < 3 for i in df.loc[human, "id"]]]
    df.loc[to_test, "split"] = "test"
    return df


def cross_dataset_split(df: pd.DataFrame, train_on: str = "daigt_v2") -> pd.DataFrame:
    # train on one dataset, test on the other(s)
    df = df.copy()
    df["split"] = np.where(df["dataset"] == train_on, "train", "test")
    return df


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Clean the unified table and add a random split.")
    ap.add_argument("--inp", default="data/unified_raw.csv")
    ap.add_argument("--out", default="data/unified_clean.csv")
    ap.add_argument("--min-tokens", type=int, default=25)
    args = ap.parse_args()

    df = pd.read_csv(args.inp)
    df = clean_frame(df, min_tokens=args.min_tokens)
    df = add_random_split(df)
    df.to_csv(args.out, index=False)
    print(f"wrote {len(df):,} cleaned rows to {args.out}")
