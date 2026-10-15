# data_quality.py - data-quality review of the feature table (report Section 4.5, Figure B4)
#
# Produces: per-class describe() statistics, missing / infinite value counts, IQR outlier
# shares per feature, and box plots of key features by class.
# Outliers are reported but NOT removed: a long or heavily punctuated text is real writing.

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import figures as F
from features import FEATURE_COLUMNS, PHRASE_COLUMNS

# readable names for the two phrase features (the style features are named in figures.NICE)
EXTRA_NAMES = {"ai_phrase_rate": "AI-phrase rate /100 words", "human_phrase_rate": "Human-phrase rate /100 words"}
# features shown in the box-plot figure: rhythm, vocabulary, readability, punctuation, phrasing
BOX = ["sent_len_cv", "ttr", "avg_syllables_per_word", "comma_ratio", "ai_phrase_rate", "human_phrase_rate"]


# Tukey rule: a value is an outlier if it lies more than 1.5 x IQR outside the quartiles
def iqr_outliers(df, cols):
    rows = []
    for c in cols:
        x = df[c].replace([np.inf, -np.inf], np.nan).dropna()
        q1, q3 = x.quantile([0.25, 0.75])
        lo, hi = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
        out = (x < lo) | (x > hi)
        # also split the outlier share by class to check outliers are not specific to one label
        rows.append({"feature": c, "q1": q1, "q3": q3, "lower_fence": lo, "upper_fence": hi,
                     "outliers": int(out.sum()), "outlier_share": out.mean(),
                     "outlier_share_human": out[df.loc[x.index, "label"] == 0].mean(),
                     "outlier_share_ai": out[df.loc[x.index, "label"] == 1].mean()})
    return pd.DataFrame(rows)


# one small box plot per feature, human vs AI side by side, outliers drawn as faint dots
def fig_box(df, cols, out):
    plt = F.plt
    fig, axes = plt.subplots(1, len(cols), figsize=(2.0 * len(cols), 3.0))
    for ax, c in zip(np.atleast_1d(axes), cols):
        data = [df.loc[df.label == k, c].replace([np.inf, -np.inf], np.nan).dropna() for k in (0, 1)]
        bp = ax.boxplot(data, widths=0.6, patch_artist=True, showfliers=True,
                        flierprops={"marker": ".", "markersize": 1.5, "alpha": 0.25})
        for patch, col in zip(bp["boxes"], (F.HUMAN, F.AI)):
            patch.set_facecolor(col); patch.set_alpha(0.75)
        ax.set_xticks([1, 2], ["Human", "AI"], fontsize=8)
        ax.set_title(F.NICE.get(c, EXTRA_NAMES.get(c, c)), fontsize=8)
        ax.grid(axis="x", visible=False)
    fig.suptitle("Feature spread by class (dots = IQR outliers, kept)", fontsize=10, y=1.03)
    fig.tight_layout()
    F.save(fig, out, "fig_boxplots")


def main():
    ap = argparse.ArgumentParser(description="Descriptive statistics, missing values and IQR outliers.")
    ap.add_argument("--features", default="data/features.csv")
    ap.add_argument("--out", default="data")
    ap.add_argument("--figures", default="figures")
    args = ap.parse_args()

    df = pd.read_csv(args.features)
    cols = [c for c in FEATURE_COLUMNS + PHRASE_COLUMNS if c in df.columns]
    out, figs = Path(args.out), Path(args.figures)
    figs.mkdir(parents=True, exist_ok=True)

    # describe() per class: the pandas summary the Week 4 lecture uses for a quality review
    desc = (df.groupby("label")[cols].describe().T.unstack(level=1)
            .rename(columns={0: "human", 1: "ai"}, level=0))
    desc.round(4).to_csv(out / "descriptive_stats.csv")

    # completeness: missing / infinite values per feature (these become 0 before modelling)
    bad = pd.DataFrame({"missing": df[cols].isna().sum(),
                        "infinite": np.isinf(df[cols].to_numpy()).sum(axis=0)})
    bad.to_csv(out / "missing_values.csv")

    # outlier table + box plots
    iqr = iqr_outliers(df, cols)
    iqr.round(4).to_csv(out / "outliers_iqr.csv", index=False)
    fig_box(df, [c for c in BOX if c in df.columns], figs)

    print(f"rows: {len(df):,} | features: {len(cols)}")
    print("\nmissing / infinite values:\n" + bad[bad.sum(axis=1) > 0].to_string() if bad.values.sum()
          else "\nmissing / infinite values: none")
    print("\nIQR outliers (share of rows outside 1.5 IQR):")
    print(iqr[["feature", "outliers", "outlier_share", "outlier_share_human", "outlier_share_ai"]]
          .sort_values("outlier_share", ascending=False).round(3).to_string(index=False))
    print(f"\nsaved: {out}/descriptive_stats.csv, missing_values.csv, outliers_iqr.csv, {figs}/fig_boxplots.png")


if __name__ == "__main__":
    main()
