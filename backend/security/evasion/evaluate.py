# turns one raw run into the numbers for the report: evasion rate per attack and rate with 95% intervals
# usage, from the backend folder:
#   python security/evasion/evaluate.py --label before
# evasion rate = share of AI texts the app caught that are judged "human" once attacked
# "uncertain" is counted separately as partial evasion
# each text is averaged over its 5 seeds, then texts are resampled 2,000 times for the interval,
# so the interval shows how much the result depends on which texts were picked
# writes results/<label>_summary.csv, <label>_by_seed.csv and <label>_false_positives.csv
# seed spread, achieved change rate, failed-request counts and the --count-uncertain option come
# from Rohan's analyse_baseline.py, folded in here so there is one analysis script

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
N_BOOT = 2000


def bootstrap_ci(per_text, rng, n_boot=N_BOOT):
    # 95% percentile interval of the mean, resampling texts (not seeds) with replacement
    values = np.asarray(per_text, dtype=float)
    if len(values) == 0:
        return np.nan, np.nan
    means = rng.choice(values, size=(n_boot, len(values)), replace=True).mean(axis=1)
    return np.percentile(means, 2.5), np.percentile(means, 97.5)


def evasion_table(raw, rng, failed, count_uncertain=False, n_boot=N_BOOT):
    ai = raw[raw["label"] == "ai"]
    orig = ai[ai["attack"] == "original"].set_index("id")
    # only texts this run's app caught can be evaded; normally all of them, since selection required it
    caught = orig.index[orig["verdict"] == "ai"]
    attacked = ai[(ai["attack"] != "original") & ai["id"].isin(caught)].copy()
    # by default only "human" counts as evaded; --count-uncertain also counts "uncertain"
    evaded = attacked["verdict"] != "ai" if count_uncertain else attacked["verdict"] == "human"
    attacked["evaded"] = evaded
    attacked["uncertain"] = attacked["verdict"] == "uncertain"
    attacked["prob_drop"] = attacked["id"].map(orig["probability"]) - attacked["probability"]
    # share of characters really changed, can be lower than asked when a text has few eligible letters
    attacked["achieved"] = pd.to_numeric(attacked["n_changed"], errors="coerce") / attacked["n_chars"]

    rows, by_seed = [], []
    for (attack, rate), g in attacked.groupby(["attack", "rate"], sort=False):
        per_text = g.groupby("id")["evaded"].mean()
        per_seed = g.groupby("seed")["evaded"].mean()
        lo, hi = bootstrap_ci(per_text, rng, n_boot)
        rows.append({
            "attack": attack, "rate": rate, "texts": len(per_text), "seeds": g["seed"].nunique(),
            "evasion_rate": per_text.mean(), "ci_low": lo, "ci_high": hi,
            "seed_min": per_seed.min(), "seed_max": per_seed.max(),
            "seed_sd": per_seed.std(ddof=1) if len(per_seed) > 1 else np.nan,
            "uncertain_rate": g["uncertain"].mean(), "mean_prob_drop": g["prob_drop"].mean(),
            "achieved_rate": g["achieved"].mean(), "failed_requests": int(failed.get((attack, rate), 0)),
            "mean_ms": g["ms"].mean(),
        })
        for seed, v in per_seed.items():
            by_seed.append({"attack": attack, "rate": rate, "seed": int(seed),
                            "texts": int((g["seed"] == seed).sum()), "evasion_rate": v})
    return pd.DataFrame(rows), pd.DataFrame(by_seed), len(caught), len(orig)


def false_positive_table(raw, rng):
    # share of human texts wrongly flagged AI, unchanged and under each attack
    hum = raw[raw["label"] == "human"].copy()
    hum["flagged"] = hum["verdict"] == "ai"
    rows = []
    for (attack, rate), g in hum.groupby(["attack", "rate"], sort=False):
        per_text = g.groupby("id")["flagged"].mean()
        lo, hi = bootstrap_ci(per_text, rng)
        rows.append({"attack": attack, "rate": rate, "texts": len(per_text),
                     "false_positive_rate": per_text.mean(), "ci_low": lo, "ci_high": hi})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser(description="Evasion rates with 95% bootstrap intervals for one run.")
    ap.add_argument("--label", required=True, choices=["before", "after"])
    ap.add_argument("--count-uncertain", action="store_true",
                    help="count an 'uncertain' verdict as evasion too (default: only 'human' counts)")
    ap.add_argument("--n-boot", type=int, default=N_BOOT, help="bootstrap resamples")
    ap.add_argument("--boot-seed", type=int, default=0, help="bootstrap seed, fixed so intervals are reproducible")
    args = ap.parse_args()

    raw = pd.read_csv(RESULTS / f"{args.label}_raw.csv")
    errors = raw["error"].notna().sum()
    failed = raw[raw["error"].notna()].groupby(["attack", "rate"]).size()
    raw = raw[raw["error"].isna()]
    rng = np.random.default_rng(args.boot_seed)

    evasion, by_seed, n_caught, n_ai = evasion_table(raw, rng, failed, args.count_uncertain, args.n_boot)
    fps = false_positive_table(raw, rng)
    evasion.to_csv(RESULTS / f"{args.label}_summary.csv", index=False)
    by_seed.to_csv(RESULTS / f"{args.label}_by_seed.csv", index=False)
    fps.to_csv(RESULTS / f"{args.label}_false_positives.csv", index=False)

    print(f"{args.label}: {len(raw)} scored requests, {errors} failed and left out")
    print(f"AI texts caught unchanged: {n_caught}/{n_ai}"
          + ("  (counting 'uncertain' as evasion)" if args.count_uncertain else "") + "\n")
    print(f"{'attack':16} {'rate':>5} {'evasion':>8}  {'95% interval':>15}  {'uncertain':>9}")
    for r in evasion.itertuples():
        print(f"{r.attack:16} {r.rate:>5.2f} {r.evasion_rate:>8.1%}  "
              f"{r.ci_low:>6.1%} to {r.ci_high:>6.1%}  {r.uncertain_rate:>9.1%}")
    if fps.empty:
        print("\nno human texts scored yet, false positives skipped")
    else:
        base = fps[fps["attack"] == "original"].iloc[0]
        print(f"\nhuman texts flagged AI, unchanged: {base.false_positive_rate:.1%} "
              f"({base.ci_low:.1%} to {base.ci_high:.1%})")
        worst = fps.sort_values("false_positive_rate").iloc[-1]
        print(f"highest under attack: {worst.attack} {worst.rate:.2f} -> {worst.false_positive_rate:.1%}")
    print(f"\nsaved {args.label}_summary.csv, {args.label}_by_seed.csv and {args.label}_false_positives.csv in {RESULTS}")


if __name__ == "__main__":
    main()
