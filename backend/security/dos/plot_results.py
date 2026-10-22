# turns the before and after probe results into one chart for the report and video
# usage, after both runs: python security/dos/plot_results.py
# saves security/dos/results/dos_before_after.png

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # no window needed, just the png
import matplotlib.pyplot as plt

RESULTS = Path(__file__).resolve().parent / "results"
COLOURS = {"before": "#c0392b", "after": "#2471a3"}


def load_rows(name):
    path = RESULTS / name
    if not path.exists():
        return None
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def heavy_windows(rows):
    # one (start, end) pair per heavy upload round
    starts = [float(r["t_s"]) for r in rows if r["kind"] == "heavy_start"]
    ends = [float(r["t_s"]) for r in rows if r["kind"] == "heavy_done"]
    return list(zip(starts, ends))


def main():
    labels = [lab for lab in ("before", "after") if (RESULTS / f"{lab}_timeline.csv").exists()]
    if not labels:
        raise SystemExit("no results yet, run dos_probe.py with --label before and --label after first")

    fig, (ax_time, ax_flood) = plt.subplots(1, 2, figsize=(13, 4.8), gridspec_kw={"width_ratios": [1.6, 1]})

    # left: how long a health check waits while someone uploads a heavy scanned pdf
    for lab in labels:
        rows = load_rows(f"{lab}_timeline.csv")
        health = [r for r in rows if r["kind"] == "health"]
        ax_time.plot([float(r["t_s"]) for r in health], [float(r["ms"]) for r in health],
                     marker=".", linestyle="none", color=COLOURS[lab], label=f"{lab}: health check")
        # a slow ping is drawn as a bar across the time it was stuck waiting
        for r in health:
            t, ms = float(r["t_s"]), float(r["ms"])
            if ms > 100:
                ax_time.hlines(ms, t, t + ms / 1000, color=COLOURS[lab], linewidth=3)
                ax_time.annotate(f"health check waited {ms / 1000:.1f} s", (t + ms / 2000, ms),
                                 textcoords="offset points", xytext=(0, 6), ha="center",
                                 fontsize=8, color=COLOURS[lab])
        for i, (start, end) in enumerate(heavy_windows(rows)):
            ax_time.axvspan(start, end, color=COLOURS[lab], alpha=0.08,
                            label=f"{lab}: heavy upload running" if i == 0 else None)
    ax_time.set_yscale("log")
    ax_time.set_xlabel("seconds since probe started")
    ax_time.set_ylabel("health check response time (ms, log)")
    ax_time.set_title("Is the app still responsive while heavy uploads run?")
    ax_time.set_ylim(top=ax_time.get_ylim()[1] * 4)  # room above the stuck ping for its label
    ax_time.legend(fontsize=8, loc="center right")
    ax_time.grid(True, which="both", alpha=0.3)

    # right: what happened to the flood requests, all rounds added together
    statuses = sorted({r["status"] for lab in labels for r in load_rows(f"{lab}_flood.csv")}, key=int)
    width = 0.8 / len(labels)
    for i, lab in enumerate(labels):
        rows = load_rows(f"{lab}_flood.csv")
        counts = [sum(r["status"] == s for r in rows) for s in statuses]
        xs = [j + i * width for j in range(len(statuses))]
        bars = ax_flood.bar(xs, counts, width=width, color=COLOURS[lab], label=lab)
        ax_flood.bar_label(bars, fontsize=8)
    names = {"0": "timeout", "200": "200 OK", "503": "503 busy"}
    ax_flood.set_xticks([j + width * (len(labels) - 1) / 2 for j in range(len(statuses))])
    ax_flood.set_xticklabels([names.get(s, s) for s in statuses])
    ax_flood.set_ylabel("requests, all rounds")
    ax_flood.set_title("Flood of simultaneous checks\n(after: a fixed queue answers what fits, refuses the rest at once)", fontsize=10)
    ax_flood.legend(fontsize=8)

    # headline numbers under the chart so the picture explains itself
    notes = []
    for lab in labels:
        s = json.loads((RESULTS / f"{lab}_summary.json").read_text())
        h = s["health_during_heavy_ms"]
        notes.append(f"{lab}: {s['rounds']} rounds, health p95 {h['p95']} ms, max {h['max']} ms during heavy uploads")
    fig.text(0.01, 0.01, "   |   ".join(notes), fontsize=8)

    fig.tight_layout(rect=(0, 0.05, 1, 1))
    out = RESULTS / "dos_before_after.png"
    fig.savefig(out, dpi=150)
    print(f"saved {out}")


if __name__ == "__main__":
    main()
