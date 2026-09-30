# figures.py - data-analysis figures for the report (reads data/features.csv).
# Each figure backs one claim in the Data Analysis section:
#   dataset_composition   -> what data we have (sources, classes, HC3 domains)
#   length_by_source      -> length differs by source and the human/AI gap reverses
#   effect_sizes          -> which features separate human vs AI, consistently in both sources
#   feature_distributions -> the three strongest signals shown as full distributions
#   feature_correlation   -> which features are redundant with each other
#   cluster_silhouette    -> how k was chosen for clustering
#   cluster_profile       -> what makes each AI-text cluster different
#   cluster_composition   -> which generators fall in each cluster (label-free check)

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

import cluster
from features import FEATURE_COLUMNS

# one colour per meaning, used the same way in every figure (validated colour-blind safe)
HUMAN, AI = "#2a78d6", "#eb6834"
DAIGT, HC3 = "#1baf7a", "#4a3aa7"
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
CATEGORICAL = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#4a3aa7"]
OTHER = "#b9b8b3"
# diverging: blue (below average) -> grey (average) -> red (above average)
DIVERGING = LinearSegmentedColormap.from_list("div", ["#2a78d6", "#f0efec", "#e34948"])

plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9,
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "legend.frameon": False, "savefig.dpi": 200, "savefig.bbox": "tight",
})

NICE = {  # readable feature names for axes
    "ttr": "Type-token ratio", "hapax_ratio": "Hapax ratio", "yules_k": "Yule's K",
    "stopword_ratio": "Stopword ratio", "mean_word_len": "Mean word length",
    "uppercase_ratio": "Uppercase ratio", "n_sentences": "Sentence count",
    "sent_len_mean": "Sentence length (mean)", "sent_len_std": "Sentence length (std)",
    "sent_len_cv": "Burstiness (sentence-length CV)", "comma_ratio": "Comma ratio",
    "semicolon_ratio": "Semicolon ratio", "exclaim_ratio": "Exclamation ratio",
    "question_ratio": "Question-mark ratio", "flesch_reading_ease": "Flesch reading ease",
    "gunning_fog": "Gunning fog", "smog_index": "SMOG index",
    "avg_syllables_per_word": "Syllables per word",
}
FAMILIES = {  # substring -> family, checked in this order
    "GPT / ChatGPT": ["chatgpt", "chat_gpt", "gpt4"],
    "Mistral": ["mistral"],
    "Llama": ["llama"],
    "Claude": ["claude"],
    "PaLM": ["palm"],
    "Falcon": ["falcon"],
    "Cohere": ["cohere"],
}
SRC = {"daigt_v2": "DAIGT-v2 (essays)", "hc3": "HC3 (Q&A)"}


def save(fig, out, name):
    fig.savefig(out / f"{name}.png")
    plt.close(fig)
    print("  saved", name)


def fig_composition(df, out):
    fig, (a, b) = plt.subplots(1, 2, figsize=(9, 2.8), gridspec_kw={"width_ratios": [1, 1.4]})
    # (a) rows per source and class
    srcs = ["daigt_v2", "hc3"]
    y = np.arange(len(srcs))
    for off, lab, col, name in [(-0.18, 0, HUMAN, "Human"), (0.18, 1, AI, "AI")]:
        v = [((df.dataset == s) & (df.label == lab)).sum() for s in srcs]
        a.barh(y + off, v, height=0.34, color=col, label=name)
        for yi, vi in zip(y + off, v):
            a.text(vi, yi, f" {vi:,}", va="center", fontsize=8, color=INK)
    a.set_yticks(y, [SRC[s] for s in srcs]); a.invert_yaxis()
    a.set_xlabel("Passages after cleaning"); a.set_title("Passages by source and class")
    a.set_xlim(0, df[df.dataset == "hc3"].label.value_counts().max() * 1.25)
    a.legend(loc="lower right")
    # (b) HC3 subject domains
    h = df[df.dataset == "hc3"]
    doms = h.domain.value_counts().index.tolist()
    y = np.arange(len(doms))
    for off, lab, col in [(-0.18, 0, HUMAN), (0.18, 1, AI)]:
        v = [((h.domain == d) & (h.label == lab)).sum() for d in doms]
        b.barh(y + off, v, height=0.34, color=col)
        for yi, vi in zip(y + off, v):
            b.text(vi, yi, f" {vi:,}", va="center", fontsize=7.5, color=INK)
    b.set_yticks(y, doms); b.invert_yaxis()
    b.set_xlabel("Passages"); b.set_title("HC3 passages by domain")
    b.set_xlim(0, h.groupby(["domain", "label"]).size().max() * 1.22)
    save(fig, out, "fig_dataset_composition")


def fig_length(df, out):
    fig, axes = plt.subplots(1, 2, figsize=(9, 2.9), sharey=True)
    bins = np.linspace(np.log10(25), np.log10(df.n_tokens.max()), 45)
    for ax, s in zip(axes, ["daigt_v2", "hc3"]):
        part = df[df.dataset == s]
        for lab, col, name in [(0, HUMAN, "Human"), (1, AI, "AI")]:
            v = np.log10(part.loc[part.label == lab, "n_tokens"].clip(lower=1))
            ax.hist(v, bins=bins, density=True, histtype="step", linewidth=2, color=col, label=name)
            med = 10 ** v.median()
            ax.axvline(np.log10(med), color=col, linestyle="--", linewidth=1)
        ticks = [25, 50, 100, 200, 500, 1000, 2000]
        ax.set_xticks(np.log10(ticks), [str(t) for t in ticks])
        ax.set_xlabel("Tokens per passage (log scale)"); ax.set_title(SRC[s])
    top = axes[0].get_ylim()[1] * 1.15  # headroom so median labels sit above the curves
    axes[0].set_ylim(0, top)
    for ax, s in zip(axes, ["daigt_v2", "hc3"]):
        part = df[df.dataset == s]
        meds = {lab: part.loc[part.label == lab, "n_tokens"].median() for lab in (0, 1)}
        for lab, name in [(0, "human"), (1, "AI")]:
            right = meds[lab] >= meds[1 - lab]  # larger median labelled to the right, smaller to the left
            ax.text(np.log10(meds[lab]), top * 0.98, f" {name} {meds[lab]:.0f} ",
                    ha="left" if right else "right", va="top", fontsize=8, color=INK)
    axes[0].set_ylabel("Density"); axes[0].legend(loc="center right")
    fig.suptitle("The human/AI length gap reverses between sources", fontsize=10, y=1.02)
    save(fig, out, "fig_length_by_source")


def cohens_d(a, b):
    # standardised mean difference, so features on different scales can be compared
    pooled = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
    return (b.mean() - a.mean()) / pooled if pooled > 0 else 0.0


def fig_effect_sizes(df, cols, out):
    rows = []
    for c in cols:
        r = {"feature": c}
        for s in ["daigt_v2", "hc3"]:
            p = df[df.dataset == s]
            r[s] = cohens_d(p.loc[p.label == 0, c], p.loc[p.label == 1, c])
        r["all"] = cohens_d(df.loc[df.label == 0, c], df.loc[df.label == 1, c])
        rows.append(r)
    es = pd.DataFrame(rows)
    # robust signal = same sign in both sources; score it by the weaker of the two effects
    same = np.sign(es.daigt_v2) == np.sign(es.hc3)
    es["consistent"] = same & (es[["daigt_v2", "hc3"]].abs().min(axis=1) >= 0.2)
    es["score"] = np.where(es.consistent, es[["daigt_v2", "hc3"]].abs().min(axis=1), -es[["daigt_v2", "hc3"]].abs().max(axis=1))
    es = es.sort_values("score")
    es.drop(columns="score").to_csv(out / "effect_sizes.csv", index=False)

    fig, ax = plt.subplots(figsize=(7.2, 5.6))
    y = np.arange(len(es))
    ax.axvspan(-0.2, 0.2, color="#f0efec", zorder=0)  # |d| < 0.2 is conventionally negligible
    ax.axvline(0, color=INK2, linewidth=0.8)
    ax.hlines(y, es.daigt_v2, es.hc3, color=GRID, linewidth=2, zorder=1)
    ax.scatter(es.daigt_v2, y, s=40, color=DAIGT, label=SRC["daigt_v2"], zorder=3, edgecolor="white", linewidth=1)
    ax.scatter(es.hc3, y, s=40, color=HC3, label=SRC["hc3"], zorder=3, edgecolor="white", linewidth=1)
    n_inc = int((~es.consistent).sum())
    ax.axhline(n_inc - 0.5, color=INK2, linewidth=0.8, linestyle=":")
    ax.text(-1.55, n_inc - 0.35, "▲ consistent in both sources", ha="left", va="bottom", fontsize=8, color=INK, weight="bold")
    ax.text(-1.55, n_inc - 0.65, "▼ weak, or direction depends on source", ha="left", va="top", fontsize=8, color=INK, weight="bold")
    ax.set_yticks(y, [NICE[f] for f in es.feature])
    ax.set_xlim(-1.6, 1.6)
    ax.set_xlabel("Effect size, Cohen's d  (negative = lower in AI text, positive = higher)")
    ax.set_title("Human vs AI difference per feature, measured separately in each source")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2)
    ax.grid(axis="y", visible=False)
    save(fig, out, "fig_effect_sizes")


def fig_distributions(df, out):
    feats = ["sent_len_cv", "avg_syllables_per_word", "flesch_reading_ease"]
    fig, axes = plt.subplots(1, 3, figsize=(9.5, 2.8))
    for ax, f in zip(axes, feats):
        lo, hi = df[f].quantile([0.01, 0.99])  # clip extreme tails so the bulk is visible
        bins = np.linspace(lo, hi, 50)
        for lab, col, name in [(0, HUMAN, "Human"), (1, AI, "AI")]:
            v = df.loc[df.label == lab, f]
            v = v[(v >= lo) & (v <= hi)]  # drop extreme tails (not clip) so edge bins are not inflated
            ax.hist(v, bins=bins, density=True, histtype="step", linewidth=2, color=col, label=name)
            ax.axvline(v.median(), color=col, linestyle="--", linewidth=1)
        ax.set_title(NICE[f]); ax.set_yticks([])
    axes[0].set_ylabel("Density"); axes[0].legend(loc="upper right")
    fig.suptitle("Three signals that hold in both sources (dashed = class median)", fontsize=10, y=1.03)
    save(fig, out, "fig_feature_distributions")


def fig_correlation(df, cols, out):
    corr = df[cols].corr()
    fig, ax = plt.subplots(figsize=(7.2, 6.2))
    im = ax.imshow(corr, cmap=DIVERGING, vmin=-1, vmax=1)
    ax.set_xticks(range(len(cols)), [NICE[c] for c in cols], rotation=90, fontsize=7.5)
    ax.set_yticks(range(len(cols)), [NICE[c] for c in cols], fontsize=7.5)
    ax.grid(False)
    for i in range(len(cols)):
        for j in range(len(cols)):
            if i != j and abs(corr.iloc[i, j]) >= 0.7:  # only label the strongly redundant pairs
                ax.text(j, i, f"{corr.iloc[i, j]:.2f}", ha="center", va="center", fontsize=6, color=INK)
    fig.colorbar(im, ax=ax, shrink=0.75, label="Pearson r")
    ax.set_title("Feature correlation (|r| ≥ 0.7 labelled)")
    save(fig, out, "fig_feature_correlation")


def fig_silhouette(Xs, out, chosen_k):
    rng = np.random.default_rng(0)
    idx = rng.choice(len(Xs), min(10000, len(Xs)), replace=False)  # silhouette is O(n^2), so score on a sample
    ks, scores = list(range(2, 9)), []
    for k in ks:
        lab = KMeans(k, random_state=42, n_init=5).fit_predict(Xs)
        scores.append(silhouette_score(Xs[idx], lab[idx]))
    fig, ax = plt.subplots(figsize=(5, 2.8))
    ax.plot(ks, scores, color=HUMAN, linewidth=2, marker="o", markersize=6)
    ax.scatter([chosen_k], [scores[ks.index(chosen_k)]], s=110, facecolor="none", edgecolor=AI, linewidth=2, zorder=3)
    ax.annotate(f"chosen k = {chosen_k}\n(most interpretable)", (chosen_k, scores[ks.index(chosen_k)]),
                xytext=(10, 18), textcoords="offset points", fontsize=8, color=INK)
    ax.set_xlabel("Number of clusters k"); ax.set_ylabel("Silhouette (10k sample)")
    ax.set_title("Silhouette is low for every k: AI styles blend into each other")
    pd.DataFrame({"k": ks, "silhouette": scores}).to_csv(out / "silhouette.csv", index=False)
    save(fig, out, "fig_cluster_silhouette")


def fig_cluster_profile(sub, cols, out):
    z = (sub.groupby("cluster")[cols].mean() - sub[cols].mean()) / sub[cols].std()
    fig, ax = plt.subplots(figsize=(10, 3.2))
    im = ax.imshow(z.clip(-2, 2), cmap=DIVERGING, vmin=-2, vmax=2, aspect="auto")
    ax.set_xticks(range(len(cols)), [NICE[c] for c in cols], rotation=60, ha="right", fontsize=7.5)
    sizes = sub.cluster.value_counts().sort_index()
    ax.set_yticks(range(len(z)), [f"C{c}  (n={sizes[c]:,})" for c in z.index])
    ax.grid(False)
    for i in range(z.shape[0]):
        for j in range(z.shape[1]):
            v = z.iloc[i, j]
            if abs(v) >= 0.5:  # label only the deviations that define a cluster
                ax.text(j, i, f"{v:+.1f}", ha="center", va="center", fontsize=6.5, color=INK)
    fig.colorbar(im, ax=ax, shrink=0.9, label="z vs overall AI mean")
    ax.set_title("What makes each AI cluster different (red = above average, blue = below)")
    save(fig, out, "fig_cluster_profile")


def fig_cluster_composition(sub, out):
    # group generator variants into model families; each family keeps a fixed colour, the rest -> 'Other'
    fam = sub.generator.map(lambda g: next((f for f, keys in FAMILIES.items() if any(k in g.lower() for k in keys)), "Other"))
    order = [f for f in FAMILIES if f in set(fam)] + ["Other"]
    comp = pd.crosstab(sub.cluster, fam, normalize="index").reindex(columns=order, fill_value=0)
    fig, ax = plt.subplots(figsize=(9, 3))
    left = np.zeros(len(comp))
    for i, name in enumerate(comp.columns):
        col = OTHER if name == "Other" else CATEGORICAL[i]
        ax.barh(range(len(comp)), comp[name], left=left, color=col, edgecolor="white", linewidth=1.5, label=name)
        for r, (l, w) in enumerate(zip(left, comp[name])):
            if w >= 0.12:  # direct-label only the large segments
                ax.text(l + w / 2, r, f"{w:.0%}", ha="center", va="center", fontsize=7.5, color="white")
        left += comp[name].to_numpy()
    ax.set_yticks(range(len(comp)), [f"C{c}" for c in comp.index]); ax.invert_yaxis()
    ax.set_xlim(0, 1); ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_xlabel("Share of cluster"); ax.grid(False)
    ax.set_title("Model families within each cluster (clustering never saw these labels)")
    ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.28), fontsize=7.5)
    save(fig, out, "fig_cluster_composition")


def main():
    ap = argparse.ArgumentParser(description="Data-analysis figures for the report.")
    ap.add_argument("--features", default="data/features.csv")
    ap.add_argument("--out", default="figures")
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--no-silhouette", action="store_true", help="skip the slow k scan")
    args = ap.parse_args()

    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(args.features)
    cols = [c for c in FEATURE_COLUMNS if c in df.columns]

    print("dataset + feature figures")
    fig_composition(df, out)
    fig_length(df, out)
    fig_effect_sizes(df, cols, out)
    fig_distributions(df, out)
    fig_correlation(df, cols, out)

    print("clustering figures")
    # same settings as run_pipeline, so the figures match the reported clusters
    sub, _, _, Xs = cluster.fit_within_class(df, cols, within_class=1, k=args.k, clip_z=6.0)
    if not args.no_silhouette:
        fig_silhouette(Xs, out, args.k)
    fig_cluster_profile(sub, cols, out)
    fig_cluster_composition(sub, out)
    print(f"done -> {out}/")


if __name__ == "__main__":
    main()
