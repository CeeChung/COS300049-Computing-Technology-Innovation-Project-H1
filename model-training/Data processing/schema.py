# load raw sources and map them onto one unified table.
# Unified columns: id, text, label(1=AI,0=human), dataset, generator, domain, n_tokens, split

from __future__ import annotations

import json
import hashlib
from pathlib import Path

import pandas as pd

UNIFIED_COLUMNS = [
    "id", "text", "label", "dataset", "generator", "domain", "n_tokens", "split",
]

# DAIGT sources that are human corpora; everything else in that column is a model.
DAIGT_HUMAN_CORPORA = {"persuade_corpus", "train_essays"}


def _make_id(dataset: str, text: str, n: int) -> str:
    # content hash so the same text always gets the same id
    h = hashlib.sha1(text.encode("utf-8", "ignore")).hexdigest()[:12]
    return f"{dataset}_{n:07d}_{h}"


def _n_tokens(text: str) -> int:
    return len(str(text).split())


# DAIGT-v2 is already one row per essay, so it only needs a column mapping.
def load_daigt(csv_path: str | Path) -> pd.DataFrame:
    raw = pd.read_csv(csv_path)

    needed = {"text", "label", "prompt_name", "source"}
    missing = needed - set(raw.columns)
    if missing:
        raise ValueError(f"DAIGT-v2 file is missing columns: {missing}")

    rows = []
    for i, r in raw.iterrows():
        text = str(r["text"])
        label = int(r["label"])
        corpus = str(r["source"])
        # 'source' holds either a human corpus name or a model name -> split it into 'generator'.
        generator = "human" if corpus in DAIGT_HUMAN_CORPORA else corpus
        rows.append({
            "id": _make_id("daigt_v2", text, i),
            "text": text,
            "label": label,
            "dataset": "daigt_v2",
            "generator": generator,
            "domain": str(r["prompt_name"]),
            "n_tokens": _n_tokens(text),
            "split": "",
        })
    return pd.DataFrame(rows, columns=UNIFIED_COLUMNS)


# HC3 is nested (one question -> lists of answers), so it must be exploded into rows.
def load_hc3(jsonl_path: str | Path, prepend_question: bool = False) -> pd.DataFrame:
    # HC3 stores lists of answers per question -> emit one row per answer
    rows = []
    n = 0
    with open(jsonl_path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            domain = str(rec.get("source", "hc3"))
            question = str(rec.get("question", "")).strip()

            def emit(answer: str, label: int, generator: str):
                nonlocal n
                answer = str(answer).strip()
                if not answer:
                    return
                # answer only by default: the model should judge the writing, not the question text.
                text = f"{question}\n\n{answer}" if prepend_question else answer
                rows.append({
                    "id": _make_id("hc3", text, n),
                    "text": text,
                    "label": label,
                    "dataset": "hc3",
                    "generator": generator,
                    "domain": domain,
                    "n_tokens": _n_tokens(text),
                    "split": "",
                })
                n += 1

            for ans in rec.get("human_answers", []) or []:
                emit(ans, label=0, generator="human")
            for ans in rec.get("chatgpt_answers", []) or []:
                emit(ans, label=1, generator="chatgpt")

    return pd.DataFrame(rows, columns=UNIFIED_COLUMNS)


# Every source must match UNIFIED_COLUMNS exactly before the tables are stacked.
def unify(frames: list[pd.DataFrame]) -> pd.DataFrame:
    for f in frames:
        assert list(f.columns) == UNIFIED_COLUMNS, "a source did not match the unified schema"
    return pd.concat(frames, ignore_index=True)


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Build the unified table from raw sources.")
    ap.add_argument("--daigt", required=True)
    ap.add_argument("--hc3", default=None)
    ap.add_argument("--out", default="data/unified_raw.csv")
    args = ap.parse_args()

    frames = [load_daigt(args.daigt)]
    if args.hc3:
        frames.append(load_hc3(args.hc3))
    table = unify(frames)

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(args.out, index=False)
    print(f"wrote {len(table):,} rows to {args.out}")
    print(table.groupby(['dataset', 'label']).size())
