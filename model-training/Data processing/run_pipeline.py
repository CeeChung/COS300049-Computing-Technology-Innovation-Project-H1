#run the data-processing chain: schema -> clean -> features -> cluster.
#Outputs go to ./data. 

from __future__ import annotations

import argparse
import time
from pathlib import Path

import pandas as pd

import schema
import clean
import features as featmod
import cluster
import phrases
from features import FEATURE_COLUMNS


def main():
    ap = argparse.ArgumentParser(description="Lane A data-processing pipeline.")
    ap.add_argument("--daigt", required=True, help="path to train_v2_drcat_02.csv")
    ap.add_argument("--hc3", nargs="*", default=[], help="one or more HC3 .jsonl files")
    ap.add_argument("--outdir", default=".", help="folder that contains data/")
    ap.add_argument("--min-tokens", type=int, default=25)
    ap.add_argument("--dedup-threshold", type=float, default=0.8)
    ap.add_argument("--near-dup", dest="near_dup", action="store_true", default=True)
    ap.add_argument("--no-near-dup", dest="near_dup", action="store_false")
    ap.add_argument("--cluster-k", type=int, default=5)
    ap.add_argument("--use-lm", action="store_true", help="add GPT-2 features (slow, needs torch)")
    args = ap.parse_args()

    out = Path(args.outdir)
    (out / "data").mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    # 1) unify every source onto one schema
    print("[1/4] schema: loading + unifying sources")
    frames = [schema.load_daigt(args.daigt)]
    for p in args.hc3:
        frames.append(schema.load_hc3(p))
    unified = schema.unify(frames)
    unified.to_csv(out / "data/unified_raw.csv", index=False)
    print(f"      unified rows: {len(unified):,}")
    print(unified.groupby(['dataset', 'label']).size().to_string())

    # 2) normalise + dedup + split
    print("\n[2/4] clean: normalise + dedup + split")
    cleaned = clean.clean_frame(unified, min_tokens=args.min_tokens,
                                dedup_threshold=args.dedup_threshold) \
        if args.near_dup else _clean_no_neardup(unified, args.min_tokens)
    cleaned = clean.add_random_split(cleaned)
    cleaned.to_csv(out / "data/unified_clean.csv", index=False)
    print(f"      split counts: {cleaned['split'].value_counts().to_dict()}")

    # 3) phrase lexicon (train split only) + feature table
    print("\n[3/4] features: fitting phrase lexicon on train, extracting feature table")
    lex, table = phrases.fit_lexicon(cleaned[cleaned["split"] == "train"])
    phrases.save_lexicon(lex, out / "data/phrase_lexicon.json")
    table.round(2).to_csv(out / "data/phrase_table.csv")
    featmod.set_lexicon(lex)
    print("      top AI phrases   : " + ", ".join(lex["ai"][:12]))
    print("      top human phrases: " + ", ".join(lex["human"][:12]))
    feat = featmod.build_feature_table(cleaned, use_lm=args.use_lm)
    feat.to_csv(out / "data/features.csv", index=False)
    print(f"      feature table: {feat.shape}")

    # 4) within-AI clustering
    print("\n[4/4] cluster: within-AI KMeans + descriptions")
    cols = [c for c in FEATURE_COLUMNS if c in feat.columns]
    if args.use_lm:
        from features import LM_FEATURE_COLUMNS
        cols += [c for c in LM_FEATURE_COLUMNS if c in feat.columns]
    # silhouette scan is printed so the choice of k can be justified in the report
    scan = cluster.choose_k(_standardise(feat[feat['label'] == 1][cols]), k_range=range(2, 9))
    print("      silhouette scan:\n" + scan.to_string(index=False))
    sub, scaler, km, Xs = cluster.fit_within_class(feat, cols, within_class=1, k=args.cluster_k)
    cluster.composition(sub, "generator").to_csv(out / "data/cluster_composition.csv")
    desc = cluster.describe_clusters(sub, cols)
    desc.to_csv(out / "data/cluster_descriptions.csv", index=False)
    print("      cluster descriptions:\n" + desc.to_string(index=False))

    print(f"\nDONE in {time.time()-t0:.0f}s. Artifacts in {out/'data'}.")


def _standardise(df):
    from sklearn.preprocessing import StandardScaler
    return StandardScaler().fit_transform(df.fillna(0.0))


def _clean_no_neardup(df, min_tokens):
    # normalise + filter + exact dedup only (skips MinHash)
    df = df.copy()
    df["text"] = df["text"].map(clean.normalise_text)
    df["n_tokens"] = df["text"].str.split().map(len)
    df = df[df["n_tokens"] >= min_tokens].drop_duplicates(subset=["text"]).reset_index(drop=True)
    df["text"] = df["text"].map(lambda t: clean.mask_pii(t)[0])
    print(f"      (no near-dup) rows after exact dedup + filter: {len(df):,}")
    return df


if __name__ == "__main__":
    main()
