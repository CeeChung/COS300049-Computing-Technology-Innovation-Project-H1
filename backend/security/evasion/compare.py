# before vs after: one small chart per attack, evasion rate against attack strength, with 95% intervals
# usage, after evaluate.py has run for before (and after, once the defence is in), from the backend folder:
#   python security/evasion/compare.py
# works with only the before run too, so the baseline chart can be shown on its own
# writes results/evasion_before_after.png and results/comparison.csv

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # no window needed, just the png
import matplotlib.pyplot as plt
import pandas as pd

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"

COLOURS = {"before": "#eb6834", "after": "#2a78d6"}  # validated colourblind-safe pair
TEXT, MUTED, GRID = "#0b0b0b", "#52514e", "#e6e5e1"
ORDER = ["cyrillic", "greek", "unseen_lookalikes", "bidi", "mixed", "zero_width", "unusual_spaces", "fullwidth", "paraphrase"]
NAMES = {"cyrillic": "Cyrillic look-alikes", "greek": "Greek look-alikes", "bidi": "Bidi controls",
         "mixed": "All mixed", "zero_width": "Zero-width", "unusual_spaces": "Unusual spaces",
         "fullwidth": "Fullwidth letters", "paraphrase": "Paraphrase (word swaps)",
         "unseen_lookalikes": "Armenian & Cherokee look-alikes"}


def load():
    frames = []
    for label in ("before", "after"):
        f = RESULTS / f"{label}_summary.csv"
        if f.exists():
            frames.append(pd.read_csv(f).assign(run=label))
    if not frames:
        raise SystemExit("no summaries yet, run evaluate.py --label before first")
    return pd.concat(frames)


def main():
    data = load()
    runs = [r for r in ("before", "after") if r in set(data["run"])]
    fig, axes = plt.subplots(3, 3, figsize=(12, 9.5), sharey=True)

    for ax, attack in zip(axes.flat, ORDER):
        part = data[data["attack"] == attack]
        for run in runs:
            g = part[part["run"] == run].sort_values("rate")
            if g.empty:
                continue
            x = list(range(len(g)))
            y, lo, hi = g["evasion_rate"] * 100, g["ci_low"] * 100, g["ci_high"] * 100
            ax.fill_between(x, lo, hi, color=COLOURS[run], alpha=0.15, linewidth=0)
            ax.plot(x, y, color=COLOURS[run], linewidth=2, marker="o", markersize=6, label=run)
            ax.set_xticks(x)
            ax.set_xticklabels(["words" if attack == "paraphrase" else f"{r:.0%}" for r in g["rate"]])
        ax.set_title(NAMES[attack], fontsize=10, color=TEXT, loc="left")
        before = part[part["run"] == "before"]
        if not before.empty and before["evasion_rate"].max() < 0.01:
            # honest label: character tricks the existing cleaning undoes, or word swaps too weak to matter
            note = ("word swaps alone did not fool the model" if attack == "paraphrase"
                    else "already removed by existing cleaning")
            ax.text(0.02, 0.9, note, transform=ax.transAxes, fontsize=8, color=MUTED)
        ax.set_ylim(-3, 103)
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.tick_params(colors=MUTED, labelsize=8)

    for ax in axes[:, 0]:
        ax.set_ylabel("AI texts judged human (%)", color=MUTED, fontsize=9)
    for ax in axes[2][:2]:
        ax.set_xlabel("share of characters changed", color=MUTED, fontsize=9)
    axes[2][2].set_xlabel("every known word swapped", color=MUTED, fontsize=9)
    handles, labels = axes.flat[0].get_legend_handles_labels()
    fig.legend(handles, [f"{lab} defence" for lab in labels], loc="upper right", ncol=2, frameon=False, fontsize=9)
    fig.suptitle("Detection evasion: how often attacked AI text is judged human (shaded = 95% interval, 5 seeds)",
                 x=0.01, ha="left", fontsize=11, color=TEXT)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    out = RESULTS / "evasion_before_after.png"
    fig.savefig(out, dpi=150)

    # the same numbers as a table for the README
    table = data.pivot_table(index=["attack", "rate"], columns="run",
                             values=["evasion_rate", "ci_low", "ci_high"]).round(4)
    table.columns = [f"{run}_{col}" for col, run in table.columns]
    table.to_csv(RESULTS / "comparison.csv")
    print(f"saved {out} and comparison.csv")


if __name__ == "__main__":
    main()
