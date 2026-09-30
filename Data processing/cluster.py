# KMeans within a single class (no labels), described by feature deviation.

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score


def choose_k(X: np.ndarray, k_range=range(2, 9), seed: int = 42) -> pd.DataFrame:
    # silhouette scan to pick k
    rows = []
    for k in k_range:
        km = KMeans(n_clusters=k, random_state=seed, n_init=10)
        labels = km.fit_predict(X)
        rows.append({"k": k, "inertia": km.inertia_,
                     "silhouette": silhouette_score(X, labels)})
    return pd.DataFrame(rows)


def fit_within_class(feat_df: pd.DataFrame, feature_cols: list[str],
                     within_class: int = 1, k: int = 4, seed: int = 42,
                     clip_z: float | None = 6.0):
    # cluster inside one label class using features only (never label/generator)
    sub = feat_df[feat_df["label"] == within_class].copy().reset_index(drop=True)
    X = sub[feature_cols].replace([np.inf, -np.inf], np.nan).fillna(0.0).to_numpy()

    scaler = StandardScaler()
    Xs = scaler.fit_transform(X)              # KMeans is scale-sensitive
    if clip_z is not None:
        Xs = np.clip(Xs, -clip_z, clip_z)     # winsorise extreme outliers

    km = KMeans(n_clusters=k, random_state=seed, n_init=10)
    sub["cluster"] = km.fit_predict(Xs)
    return sub, scaler, km, Xs


def composition(sub: pd.DataFrame, by: str) -> pd.DataFrame:
    # per-cluster share of a check column ('label' or 'generator')
    return pd.crosstab(sub["cluster"], sub[by], normalize="index").round(3)


def describe_clusters(sub: pd.DataFrame, feature_cols: list[str],
                      top_n: int = 3) -> pd.DataFrame:
    # z-score each cluster mean vs the overall mean; report top +/- deviations
    # z-score = how many std devs a cluster's mean sits from the overall AI mean;
    # the largest +/- values are what make that cluster different (the 'missing' side matters too).
    overall_mean = sub[feature_cols].mean()
    overall_std = sub[feature_cols].std().replace(0, 1e-9)

    rows = []
    for c, grp in sub.groupby("cluster"):
        z = (grp[feature_cols].mean() - overall_mean) / overall_std
        z = z.sort_values()
        low = z.head(top_n)      # unusually low ("missing" signal)
        high = z.tail(top_n)[::-1]
        rows.append({
            "cluster": c,
            "size": len(grp),
            "unusually_high": ", ".join(f"{f} (+{v:.2f})" for f, v in high.items()),
            "unusually_low": ", ".join(f"{f} ({v:.2f})" for f, v in low.items()),
        })
    return pd.DataFrame(rows)


def example_texts(sub_full: pd.DataFrame, sub_with_cluster: pd.DataFrame,
                  cluster_id: int, n: int = 2) -> list[str]:
    # first n texts in a cluster, for the write-up
    ids = sub_with_cluster.loc[sub_with_cluster["cluster"] == cluster_id, "id"].head(n)
    texts = sub_full.set_index("id").loc[ids, "text"].tolist()
    return [t[:400] + ("..." if len(t) > 400 else "") for t in texts]


if __name__ == "__main__":
    import argparse
    from features import FEATURE_COLUMNS

    ap = argparse.ArgumentParser(description="Within-class KMeans + cluster descriptions.")
    ap.add_argument("--features", default="data/features.csv")
    ap.add_argument("--within-class", type=int, default=1)
    ap.add_argument("--k", type=int, default=4)
    args = ap.parse_args()

    feat = pd.read_csv(args.features)
    cols = [c for c in FEATURE_COLUMNS if c in feat.columns]

    scan = choose_k(StandardScaler().fit_transform(
        feat[feat["label"] == args.within_class][cols].fillna(0)))
    print("silhouette scan:\n", scan.to_string(index=False))

    sub, scaler, km, Xs = fit_within_class(feat, cols, within_class=args.within_class, k=args.k)
    print("\nlabel composition:")
    print(composition(sub, "label"))
    if "generator" in sub.columns:
        print("\ngenerator composition:")
        print(composition(sub, "generator"))
    print("\ncluster descriptions:")
    print(describe_clusters(sub, cols).to_string(index=False))
