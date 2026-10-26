# python backend/security/evasion/analyse_baseline.py
#
# Baseline measurement: evasion success rate per attack type and rate, averaged over seeds, with 95% bootstrap intervals
#   baseline_evasion.csv          one row per (attack, rate)
#   baseline_evasion_by_seed.csv  one row per (attack, rate, seed)
#   baseline_before.png           the "before" chart (small multiples, one panel per attack)

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

AI_LABELS = {"ai", "1", "generated", "machine", "llm", "true", "1.0"}  # same as select_samples.py

RESULTS_DIR = Path(__file__).resolve().parent / "results"


ATTACK_ORDER = [
    "cyrillic", "greek", "zero_width", "bidi",
    "unusual_spaces", "fullwidth", "mixed", "paraphrase"
]

SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
SURFACE, INK, INK_2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"


def load(results_path):
    df = pd.read_csv(results_path)
    df["rate"] = df["rate"].round(4)
    is_ai = df["label"].astype(str).str.strip().str.lower().isin(AI_LABELS)
    df = df[is_ai].copy()
    return df


def clean_ai_ids(df):
    # keep only texts the detector flags as AI when unmodified
    orig = df[(df["attack"] == "original") & df["error"].isna()]
    flagged = set(orig.loc[orig["verdict"].astype(str).str.lower() == "ai", "id"])
    return flagged, df["id"].nunique(), len(flagged)


def bootstrap_ci(per_text, n_boot, rng):
    # resample the texts (not the seeds) with replacement; percentile interval of the mean
    n = len(per_text)
    idx = rng.integers(0, n, size=(n_boot, n))
    means = per_text[idx].mean(axis=1)
    return np.percentile(means, [2.5, 97.5])


def analyse(df, flagged, count_uncertain, n_boot, boot_seed):
    att = df[df["attack"] != "original"].copy()
    n_failed = att[att["error"].notna() | att["verdict"].isna()].groupby(["attack", "rate"]).size()
    att = att[att["error"].isna() & att["verdict"].notna() & att["id"].isin(flagged)].copy()

    verdict = att["verdict"].astype(str).str.lower()
    att["evaded"] = (verdict != "ai") if count_uncertain else (verdict == "human")
    att["uncertain"] = verdict == "uncertain"
    att["achieved"] = att["n_changed"] / att["n_chars"]

    rng = np.random.default_rng(boot_seed)
    rows, by_seed = [], []
    for (name, rate), g in att.groupby(["attack", "rate"]):
        wide = g.pivot_table(index="id", columns="seed", values="evaded", aggfunc="mean")
        per_text = wide.mean(axis=1, skipna=True).dropna().to_numpy(dtype=float)
        per_seed = wide.mean(axis=0)
        lo, hi = bootstrap_ci(per_text, n_boot, rng)
        rows.append({
            "attack": name, "rate": rate,
            "n_texts": len(per_text), "n_seeds": wide.shape[1],
            "evasion_rate": per_text.mean(), "ci_low": lo, "ci_high": hi,
            "seed_sd": per_seed.std(ddof=1) if len(per_seed) > 1 else np.nan,
            "uncertain_rate": g["uncertain"].mean(),
            "achieved_rate": g["achieved"].mean(),
            "n_failed": int(n_failed.get((name, rate), 0)),
        })
        for seed, v in per_seed.items():
            by_seed.append({"attack": name, "rate": rate, "seed": int(seed),
                            "n_texts": int(wide[seed].notna().sum()), "evasion_rate": v})

    order = {n: i for i, n in enumerate(ATTACK_ORDER)}
    summary = pd.DataFrame(rows)
    summary = summary.sort_values(["attack", "rate"], key=lambda s: s.map(order) if s.name == "attack" else s)
    return summary.reset_index(drop=True), pd.DataFrame(by_seed)


def draw_chart(summary, path, count_uncertain, n_seeds):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    names = [n for n in ATTACK_ORDER if n in set(summary["attack"])]
    names += [n for n in summary["attack"].unique() if n not in names]
    ncols = min(4, len(names))
    nrows = -(-len(names) // ncols)
    fig, axes = plt.subplots(
        nrows,
        ncols,
        figsize=(3.3 * ncols + 0.6, 2.9 * nrows + 1.5),
        sharey=True,
        facecolor=SURFACE,
        squeeze=False
    )

    for ax in axes.flat:
        ax.set_visible(False)
        
    for i, name in enumerate(names):
        ax = axes.flat[i]
        ax.set_visible(True)
        color = SERIES[ATTACK_ORDER.index(name)] if name in ATTACK_ORDER else INK_2
        d = summary[summary["attack"] == name].sort_values("rate")
        ax.set_facecolor(SURFACE)
        
        if name == "paraphrase":
            x = np.arange(len(d))
            ax.errorbar(
                x, d["evasion_rate"],
                yerr=[d["evasion_rate"] - d["ci_low"], d["ci_high"] - d["evasion_rate"]],
                fmt="o",
                color=color,
                ecolor=color,
                elinewidth=2,
                capsize=4,
                markersize=6,
                markeredgecolor=SURFACE,
                markeredgewidth=1.5
            )
            ax.set_xticks(x, [f"swap rate {r:.1f}" for r in d["rate"]])
            ax.set_xlim(-1, len(d))
        else:
            ax.fill_between(d["rate"], d["ci_low"], d["ci_high"], color=color, alpha=0.18, linewidth=0)
            ax.plot(d["rate"], d["evasion_rate"], color=color, linewidth=2, marker="o", markersize=6,
                    markeredgecolor=SURFACE, markeredgewidth=1.5)
            ax.set_xticks(d["rate"], [f"{r:.0%}" for r in d["rate"]])
            
        ax.set_title(name.replace("_", " "), loc="left", fontsize=10.5, color=INK, fontweight="bold")
        ax.set_ylim(-0.05, 1.05)
        ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
        ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
            
        ax.spines["bottom"].set_color(GRID)
        ax.tick_params(colors=INK_2, labelsize=8.5, length=0)
        ax.set_xlabel(""if name == "paraphrase" else "share of characters changed", fontsize=8.5, color=INK_2)

    what = "human or uncertain" if count_uncertain else "human"
    fig.suptitle(
        "Baseline attack evasion rate before any defence",
        x=0.012, y=0.985, ha="left", fontsize=13, color=INK, fontweight="bold"
    )
    
    fig.text(
        0.012, 0.935 if nrows > 1 else 0.89,
        "Share of AI texts (correctly flagged when unmodified) that the detector then calls"
        f" {what}. Mean over {n_seeds} seeds; band = 95% bootstrap interval.",
        ha="left", fontsize=9, color=INK_2
    )
    
    fig.tight_layout(rect=(0, 0, 1, 0.93 if nrows > 1 else 0.86))
    fig.savefig(path, dpi=160, facecolor=SURFACE)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(RESULTS_DIR / "attack_results.csv"), help="result file of evasion attacks to evaluate")
    ap.add_argument("--outdir", default=str(RESULTS_DIR))
    ap.add_argument("--n-boot", type=int, default=2000, help="bootstrap resamples")
    ap.add_argument("--boot-seed", type=int, default=0, help="bootstrap seed")
    ap.add_argument("--count-uncertain", action="store_true",
        help="count an 'uncertain' verdict as evasion too (default: only 'human' counts)")
    args = ap.parse_args()

    df = load(args.results)
    flagged, n_ai, n_kept = clean_ai_ids(df)
    print(f"{n_ai} AI texts in results; {n_kept} flagged as AI when unmodified (the rest are dropped)")

    summary, by_seed = analyse(df, flagged, args.count_uncertain, args.n_boot, args.boot_seed)
    n_seeds = int(summary["n_seeds"].max())

    out = Path(args.outdir)
    out.mkdir(parents=True, exist_ok=True)
    summary.to_csv(out / "baseline_evasion.csv", index=False)
    by_seed.to_csv(out / "baseline_evasion_by_seed.csv", index=False)
    draw_chart(summary, out / "baseline_before.png", args.count_uncertain, n_seeds)

    pd.set_option("display.width", 200)
    print(summary.round(3).to_string(index=False))
    print(f"\nfailed requests excluded: {int(summary['n_failed'].sum())}")
    print(f"wrote {out / 'baseline_evasion.csv'}, {out / 'baseline_evasion_by_seed.csv'}, "
          f"{out / 'baseline_before.png'}")


if __name__ == "__main__":
    main()