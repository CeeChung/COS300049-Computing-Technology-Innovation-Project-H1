# run_all.py - run the whole project in the right order with one command.
# Every step reads what the step before it wrote, so running them out of order mixes old and
# new results. Stops at the first failure and tells you which step to resume from.
#
#   python run_all.py                       full run (raw data -> models -> experiments)
#   python run_all.py --from-step 6         resume from step 6 (e.g. after a crash)
#   python run_all.py --skip-pipeline       data/ already up to date: start at the analysis
#   python run_all.py --list                show the steps

from __future__ import annotations

import argparse
import subprocess
import sys
import time

DP, M = "Data processing", "Modelling"
STEPS = [
    ("pipeline: schema -> clean -> phrases -> features -> clusters",
     [f"{DP}/run_pipeline.py", "--daigt", "dataset/raw/drcat/train_v2_drcat_02.csv",
      "--hc3", "dataset/raw/HC3/all.jsonl"]),
    ("data quality: describe(), missing values, IQR outliers", [f"{DP}/data_quality.py"]),
    ("clustering evaluation: elbow, DB, V-measure, DBSCAN, examples", [f"{DP}/cluster_eval.py"]),
    ("data-analysis figures", [f"{DP}/figures.py", "--features", "data/features.csv", "--out", "figures"]),
    ("split tests: random / cross-dataset / leave-one-generator-out", [f"{DP}/evaluate_splits.py"]),
    ("adversarial hard set", [f"{DP}/build_hard_set.py"]),
    ("train + compare 7 classifiers -> models/final_model.joblib", [f"{M}/train_models.py"]),
    ("ablation: with vs without phrase features", [f"{M}/feature_ablation.py"]),
    ("error analysis", [f"{M}/error_analysis.py"]),
    ("sentence-window model -> models/sentence_model.joblib", [f"{M}/sentence_model.py"]),
    ("sentence -> document score + confidence range", [f"{M}/sentence_experiment.py"]),
    ("input-type experiment (markdown / HTML / Word / PDF / OCR)", [f"{M}/input_experiment.py"]),
]


def main():
    ap = argparse.ArgumentParser(description="Run every step in order.")
    ap.add_argument("--from-step", type=int, default=1)
    ap.add_argument("--skip-pipeline", action="store_true", help="same as --from-step 2")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    start = max(args.from_step, 2 if args.skip_pipeline else 1)

    if args.list:
        for i, (name, _) in enumerate(STEPS, 1):
            print(f"{i:>2}. {name}")
        return
    t_all = time.time()
    for i, (name, cmd) in enumerate(STEPS, 1):
        if i < start:
            continue
        print(f"\n{'=' * 70}\n[{i}/{len(STEPS)}] {name}\n{'=' * 70}", flush=True)
        t0 = time.time()
        if subprocess.run([sys.executable, *cmd]).returncode != 0:
            sys.exit(f"\nstep {i} failed. Fix the error above, then resume with:  python run_all.py --from-step {i}")
        print(f"[{i}] done in {time.time() - t0:.0f}s")
    print(f"\nALL DONE in {(time.time() - t_all) / 60:.1f} min. Try:  python {M}/predict.py --text \"...\"")


if __name__ == "__main__":
    main()
