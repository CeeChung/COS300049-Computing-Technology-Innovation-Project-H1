# picks the fixed set of texts every evasion run uses, so before and after are measured on the same inputs
# 500 AI texts the live app really flags as AI (an attack can only "evade" a text that was caught)
# 500 human texts, used to measure false positives
# both come from the Assignment 2 test split, never from training data
# usage, server running, from the backend folder:
#   python security/evasion/select_texts.py
# writes security/evasion/data/selected.csv (committed, so teammates do not need the 168 MB source file)

import argparse
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from detect_client import BASE_URL, detect

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DEFAULT_DATA = REPO / "model-training" / "data" / "unified_clean.csv"
OUT = HERE / "data" / "selected.csv"


def load_test_split(path, min_words, max_chars):
    df = pd.read_csv(path, usecols=["id", "text", "label", "dataset", "domain", "split"])
    df = df[df["split"] == "test"].copy()
    df["n_words"] = df["text"].astype(str).str.split().str.len()
    # long enough to score reliably, short enough for the 20,000 character API limit
    keep = (df["n_words"] >= min_words) & (df["text"].str.len() <= max_chars)
    return df[keep].reset_index(drop=True)


def score_until(candidates, wanted, base_url, workers, accept):
    # scores candidates in shuffled order and stops once enough pass the accept test
    chosen = []
    batch = workers * 8
    with ThreadPoolExecutor(workers) as ex:
        for start in range(0, len(candidates), batch):
            rows = candidates.iloc[start:start + batch]
            results = list(ex.map(lambda t: detect(t, base_url), rows["text"]))
            for (_, row), res in zip(rows.iterrows(), results):
                if res["error"] is None and accept(res):
                    chosen.append({**row.to_dict(), "orig_verdict": res["verdict"], "orig_probability": res["probability"]})
            print(f"  scored {min(start + batch, len(candidates))}, kept {len(chosen)}/{wanted}", end="\r")
            if len(chosen) >= wanted:
                break
    print()
    return chosen[:wanted]


def main():
    ap = argparse.ArgumentParser(description="Pick the fixed text set for the evasion measurement.")
    ap.add_argument("--data", default=str(DEFAULT_DATA), help="Assignment 2 unified_clean.csv")
    ap.add_argument("--base-url", default=BASE_URL)
    ap.add_argument("--n-ai", type=int, default=500)
    ap.add_argument("--n-human", type=int, default=500)
    ap.add_argument("--min-words", type=int, default=80)
    ap.add_argument("--max-chars", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    if not Path(args.data).exists():
        sys.exit(f"{args.data} not found; it is the Assignment 2 cleaned dataset (model-training/data/unified_clean.csv)")

    df = load_test_split(args.data, args.min_words, args.max_chars)
    # shuffle with a fixed seed so anyone rerunning gets the same order
    order = list(range(len(df)))
    random.Random(args.seed).shuffle(order)
    df = df.iloc[order].reset_index(drop=True)
    ai, human = df[df["label"] == 1], df[df["label"] == 0]
    print(f"test split after length filter: {len(ai)} AI, {len(human)} human")

    print("AI texts the app flags as AI:")
    ai_rows = score_until(ai, args.n_ai, args.base_url, args.workers, lambda r: r["verdict"] == "ai")
    print("human texts (any verdict, the wrong ones are the false positives):")
    human_rows = score_until(human, args.n_human, args.base_url, args.workers, lambda r: True)

    out = pd.DataFrame(ai_rows + human_rows).drop(columns=["split"])
    out["label"] = out["label"].map({1: "ai", 0: "human"})
    Path(args.out).parent.mkdir(exist_ok=True)
    out.to_csv(args.out, index=False)

    hum = out[out["label"] == "human"]
    print(f"\nwrote {args.out}: {len(ai_rows)} AI, {len(human_rows)} human")
    print(f"human texts already flagged AI before any attack: {(hum['orig_verdict'] == 'ai').mean():.1%}")
    print("sources:", out.groupby(["label", "dataset"]).size().to_dict())


if __name__ == "__main__":
    main()
