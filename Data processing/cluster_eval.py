from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans, DBSCAN
from sklearn.metrics import (silhouette_score, davies_bouldin_score, homogeneity_score,
                             completeness_score, v_measure_score)
from sklearn.neighbors import NearestNeighbors

import cluster
import figures as F                      # shared palette + save()
from features import FEATURE_COLUMNS

SEED = 42


def family(g):
    g = str(g).lower()
    return next((f for f, keys in F.FAMILIES.items() if any(k in g for k in keys)), "Other")


def k_scan(Xs, ks, sample):
    # inertia on all rows; silhouette / DB on a fixed sample (silhouette is O(n^2))
    rng = np.random.default_rng(SEED)
    idx = rng.choice(len(Xs), min(sample, len(Xs)), replace=False)
    rows = []
    for k in ks:
        km = KMeans(n_clusters=k, random_state=SEED, n_init=10).fit(Xs)
        lab = km.labels_[idx]
        rows.append({"k": k, "inertia": km.inertia_,
                     "silhouette": silhouette_score(Xs[idx], lab),
                     "davies_bouldin": davies_bouldin_score(Xs[idx], lab)})
    return pd.DataFrame(rows)


def external(sub):
    # how well clusters line up with things we did NOT give the algorithm
    rows = []
    rng = np.random.default_rng(SEED)
    for name, truth in [("model family", sub["generator"].map(family)), ("source dataset", sub["dataset"])]:
        pred = sub["cluster"]
        rows.append({"compared_with": name,
                     "homogeneity": homogeneity_score(truth, pred),
                     "completeness": completeness_score(truth, pred),
                     "v_measure": v_measure_score(truth, pred),
                     # same cluster sizes but random assignment = what "no structure" looks like
                     "v_measure_random": v_measure_score(truth, rng.permutation(pred.to_numpy()))})
    return pd.DataFrame(rows)


def knee(y):
    # elbow of a sorted curve = point furthest from the straight line joining its ends
    x = np.linspace(0, 1, len(y)); yn = (y - y.min()) / (y.max() - y.min() + 1e-12)
    return int(np.argmax(np.abs(yn - x)))


def dbscan_eval(Xs, sample):
    rng = np.random.default_rng(SEED)
    X = Xs[rng.choice(len(Xs), min(sample, len(Xs)), replace=False)]
    min_samples = 2 * X.shape[1]
    # k-distance graph: distance to the min_samples-th neighbour, sorted; the knee suggests eps
    d = NearestNeighbors(n_neighbors=min_samples).fit(X).kneighbors(X)[0][:, -1]
    kd = np.sort(d)
    eps0 = float(kd[knee(kd)])
    rows = []
    for mult in (0.75, 1.0, 1.25, 1.5):
        eps = eps0 * mult
        lab = DBSCAN(eps=eps, min_samples=min_samples).fit_predict(X)
        core = lab != -1
        n_cl = len(set(lab[core]))
        sil = silhouette_score(X[core], lab[core]) if n_cl >= 2 and core.sum() > n_cl else np.nan
        sizes = pd.Series(lab[core]).value_counts()
        rows.append({"eps": round(eps, 3), "min_samples": min_samples, "clusters": n_cl,
                     "noise_share": 1 - core.mean(),
                     "largest_cluster_share": (sizes.iloc[0] / len(lab)) if n_cl else 0.0,
                     "silhouette_non_noise": sil})
    return pd.DataFrame(rows), kd, eps0, min_samples


def cluster_examples(sub, Xs, km_centres, cols, texts, path, n=3, chars=450):
    # typical member = smallest distance to the cluster centre (not just the first rows)
    desc = cluster.describe_clusters(sub, cols).set_index("cluster")
    lines = ["# Within-AI clusters: description + typical examples", ""]
    for c in sorted(sub["cluster"].unique()):
        idx = np.where(sub["cluster"].to_numpy() == c)[0]
        d = np.linalg.norm(Xs[idx] - km_centres[c], axis=1)
        typical = sub.iloc[idx[np.argsort(d)[:n]]]
        fam = sub.iloc[idx]["generator"].map(family).value_counts(normalize=True).head(3)
        lines += [f"## Cluster {c} ({len(idx):,} texts)",
                  f"- unusually high: {desc.loc[c, 'unusually_high']}",
                  f"- unusually low: {desc.loc[c, 'unusually_low']}",
                  "- main model families: " + ", ".join(f"{k} {v:.0%}" for k, v in fam.items()), ""]
        for _, r in typical.iterrows():
            t = str(texts.get(r["id"], "")).replace("\n", " ")
            lines += [f"> [{r['generator']}] {t[:chars]}{'...' if len(t) > chars else ''}", ""]
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def fig_k(scan, chosen, out):
    plt = F.plt
    fig, axes = plt.subplots(1, 3, figsize=(10.5, 2.8))
    for ax, col, title in [(axes[0], "inertia", "Elbow: inertia (lower = tighter)"),
                           (axes[1], "silhouette", "Silhouette (higher = better)"),
                           (axes[2], "davies_bouldin", "Davies-Bouldin (lower = better)")]:
        ax.plot(scan["k"], scan[col], "o-", color=F.INK2)
        row = scan[scan.k == chosen]
        ax.plot(row["k"], row[col], "o", color=F.AI, ms=9, label=f"chosen k = {chosen}")
        ax.set_xlabel("k"); ax.set_title(title, fontsize=9)
    axes[0].legend(fontsize=7)
    fig.tight_layout()
    F.save(fig, out, "fig_cluster_elbow")


def fig_kdist(kd, eps0, min_samples, out):
    plt = F.plt
    fig, ax = plt.subplots(figsize=(5, 2.8))
    ax.plot(np.arange(len(kd)), kd, color=F.INK2)
    ax.axhline(eps0, color=F.AI, ls="--", label=f"knee -> eps = {eps0:.2f}")
    ax.set_xlabel("AI texts, sorted"); ax.set_ylabel(f"distance to {min_samples}th neighbour")
    ax.set_title("DBSCAN k-distance graph", fontsize=9); ax.legend(fontsize=7)
    F.save(fig, out, "fig_dbscan_kdistance")


def main():
    ap = argparse.ArgumentParser(description="Evaluate within-AI clustering (Wk 6-7 methods).")
    ap.add_argument("--features", default="data/features.csv")
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--sample", type=int, default=10000)
    ap.add_argument("--out", default="data")
    ap.add_argument("--figures", default="figures")
    ap.add_argument("--text", default="data/unified_clean.csv", help="for the cluster example texts")
    args = ap.parse_args()

    feat = pd.read_csv(args.features)
    cols = [c for c in FEATURE_COLUMNS if c in feat.columns]     # same 18 style features as run_pipeline
    sub, _, km, Xs = cluster.fit_within_class(feat, cols, within_class=1, k=args.k)
    out, figs = Path(args.out), Path(args.figures)
    out.mkdir(parents=True, exist_ok=True); figs.mkdir(parents=True, exist_ok=True)

    scan = k_scan(Xs, range(2, 11), args.sample)
    ext = external(sub)
    db, kd, eps0, ms = dbscan_eval(Xs, args.sample)
    scan.round(4).to_csv(out / "cluster_k_scan.csv", index=False)
    ext.round(4).to_csv(out / "cluster_external.csv", index=False)
    db.round(4).to_csv(out / "dbscan_eval.csv", index=False)
    if Path(args.text).exists():
        t = pd.read_csv(args.text, usecols=["id", "text"])
        t = t[t["id"].isin(sub["id"])]
        cluster_examples(sub, Xs, km.cluster_centers_, cols, dict(zip(t["id"], t["text"])),
                         out / "cluster_examples.md")
    fig_k(scan, args.k, figs)
    fig_kdist(kd, eps0, ms, figs)

    print("=== choosing k ===\n" + scan.round(3).to_string(index=False))
    print("\n=== clusters vs labels we did not use ===\n" + ext.round(3).to_string(index=False))
    print("\n=== DBSCAN (sample of %d AI texts) ===\n" % min(args.sample, len(Xs)) + db.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
