# run_finetune.py - run the DistilBERT part in order with one command, logging everything.
# Needs the main run first (python run_all.py): it reads data/unified_clean.csv, data/features.csv
# and models/test_predictions.csv.
#
#   python Modelling/finetune/run_finetune.py                  check -> train -> compare -> demo
#   python Modelling/finetune/run_finetune.py --checkpoint     resume training after a crash
#   python Modelling/finetune/run_finetune.py --from-step 3    skip training, model already saved
#   python Modelling/finetune/run_finetune.py --list           show the steps

from __future__ import annotations

import argparse
import importlib.util
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]          # repo root: checkpoints/ and artifacts/ land here
FT = "Modelling/finetune"
NEEDED_PKGS = ["torch", "transformers", "datasets", "accelerate"]
NEEDED_FILES = ["data/unified_clean.csv", "data/features.csv"]
DEMO_TEXTS = [
    "honestly i didnt think the movie was that good, the ending kinda dragged and my friend fell asleep lol",
    "In conclusion, technology has significantly transformed the way we communicate, offering numerous "
    "benefits while also presenting important challenges that society must carefully consider.",
]


def check(args, log):
    # stop early with a clear message instead of failing an hour into training
    missing = [p for p in NEEDED_PKGS if importlib.util.find_spec(p) is None]
    if missing:
        log(f"missing packages: {' '.join(missing)}\ninstall with:  pip install torch==2.14.0 transformers==5.17.0 datasets==5.0.1 accelerate==1.15.0")
        return 1
    absent = [f for f in NEEDED_FILES if not (ROOT / f).exists()]
    if absent:
        log(f"missing {', '.join(absent)}: run the main pipeline first (python run_all.py)")
        return 1
    if not (ROOT / "models/test_predictions.csv").exists():
        log("note: models/test_predictions.csv not found, step 3 (compare) needs train_models.py first")
    import torch
    if torch.cuda.is_available():
        log(f"device: GPU ({torch.cuda.get_device_name(0)})")
    elif torch.backends.mps.is_available():
        log("device: Apple GPU (mps)")
    else:
        log("device: CPU only. Full training is very slow without a GPU (many hours); "
            "train on a GPU machine or Colab, copy the artifact folder back, then use --from-step 3")
    return 0


def steps(args):
    out = Path(args.outdir).as_posix()
    train = [f"{FT}/finetune.py", "--ds", "data", "--outdir", out, "--model", args.model]
    if args.checkpoint:
        train.append("--checkpoint")
    return [
        ("check packages, input files and device", check),
        ("fine-tune DistilBERT + temperature calibration + test evaluation", train),
        ("DistilBERT vs feature model on the same test rows (McNemar)",
         [f"{FT}/compare.py", "--bert", f"{out}/test_predictions.csv",
          "--out", "models/distilbert_vs_features.csv"]),
        ("demo: classify two example texts with the saved model",
         [f"{FT}/inference.py", *DEMO_TEXTS, "--artifact", out]),
    ]


def run_logged(cmd, log):
    # stream the child's output to the screen and the log file at the same time
    p = subprocess.Popen([sys.executable, "-u", *cmd], cwd=ROOT, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    for line in p.stdout:
        log(line.rstrip("\n"))
    return p.wait()


def main():
    ap = argparse.ArgumentParser(description="Run the DistilBERT steps in order.")
    ap.add_argument("--from-step", type=int, default=1)
    ap.add_argument("--checkpoint", action="store_true", help="resume training from checkpoints/")
    ap.add_argument("--outdir", default="artifacts/distilbert-ai-detector")
    ap.add_argument("--model", default="distilbert/distilbert-base-uncased")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    plan = steps(args)

    if args.list:
        for i, (name, _) in enumerate(plan, 1):
            print(f"{i}. {name}")
        return

    log_path = ROOT / "models" / "finetune_run_log.txt"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(log_path, "a", encoding="utf-8")

    def log(msg):
        print(msg, flush=True)
        fh.write(msg + "\n")
        fh.flush()

    log(f"\n##### run started {time.strftime('%Y-%m-%d %H:%M:%S')} | args: {vars(args)}")
    t_all = time.time()
    for i, (name, cmd) in enumerate(plan, 1):
        if i < args.from_step and i != 1:            # the check always runs
            continue
        log(f"\n{'=' * 70}\n[{i}/{len(plan)}] {name}\n{'=' * 70}")
        t0 = time.time()
        code = cmd(args, log) if callable(cmd) else run_logged(cmd, log)
        if code != 0:
            hint = " --checkpoint" if i == 2 else ""
            log(f"step {i} failed. Fix the error above, then resume with: "
                f"python {FT}/run_finetune.py --from-step {i}{hint}")
            fh.close()
            sys.exit(1)
        log(f"[{i}] done in {time.time() - t0:.0f}s")
    log(f"\nALL DONE in {(time.time() - t_all) / 60:.1f} min | model: {args.outdir} | "
        f"comparison: models/distilbert_vs_features.csv | log: models/finetune_run_log.txt")
    fh.close()


if __name__ == "__main__":
    main()
