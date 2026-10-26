# sends every selected text, unchanged and attacked, through POST /api/v1/detect and records the verdict
# usage, server running, from the backend folder:
#   python security/evasion/run_attacks.py --label before
#   python security/evasion/run_attacks.py --label after
# AI texts get every attack x rate x seed (the evasion measurement)
# human texts get every attack x rate once, seed 0 (the false positive check)
# results go to security/evasion/results/<label>_raw.csv; --resume carries on after a crash
# keep --workers at 4 or less: the server runs 2 jobs and queues 4, anything more gets 503 and is retried

import argparse
import csv
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from attacks import DEFAULT_ATTACKS, apply_attack, paraphrase
from detect_client import BASE_URL, detect

HERE = Path(__file__).resolve().parent
SELECTED = HERE / "data" / "selected.csv"
RESULTS = HERE / "results"

CHAR_ATTACKS = DEFAULT_ATTACKS
# labels as select_texts.py writes them ("ai"/"human") or as the dataset stores them (1/0),
# which is what Rohan's Data processing/select_samples.py writes
AI_LABELS = {"ai", "1", "1.0", "true", "generated", "machine", "llm"}
RATES = (0.05, 0.10, 0.20, 0.40)
SEEDS = (0, 1, 2, 3, 4)
FIELDS = ["id", "label", "attack", "rate", "seed", "n_chars", "n_changed",
          "verdict", "probability", "error", "ms"]


def attacked(text, attack, rate, seed, swap_rate):
    # (attacked text, characters changed); paraphrase swaps words so it has no character count
    if attack == "original":
        return text, 0
    if attack == "paraphrase":
        return paraphrase(text, swap_rate=swap_rate, seed=seed), ""
    return apply_attack(attack, text, rate, seed)


def build_jobs(selected, attacks, rates, seeds, swap_rate):
    # one job per (text, attack, rate, seed); the original is scored once per text
    jobs = []
    for _, row in selected.iterrows():
        text_seeds = seeds if row["label"] == "ai" else seeds[:1]
        jobs.append((row, "original", 0.0, 0))
        for attack in attacks:
            for seed in text_seeds:
                if attack == "paraphrase":
                    jobs.append((row, attack, swap_rate, seed))
                else:
                    for rate in rates:
                        jobs.append((row, attack, rate, seed))
    return jobs


def key(id_, attack, rate, seed):
    return f"{id_}|{attack}|{float(rate):.2f}|{int(seed)}"


def run_one(job, base_url, swap_rate):
    row, attack, rate, seed = job
    text, n_changed = attacked(str(row["text"]), attack, rate, seed, swap_rate)
    start = time.perf_counter()
    res = detect(text, base_url)
    ms = (time.perf_counter() - start) * 1000
    return {"id": row["id"], "label": row["label"], "attack": attack, "rate": rate, "seed": seed,
            "n_chars": len(text), "n_changed": n_changed, "verdict": res["verdict"],
            "probability": res["probability"], "error": res["error"], "ms": round(ms, 1)}


def main():
    ap = argparse.ArgumentParser(description="Score every selected text, unchanged and attacked.")
    ap.add_argument("--label", required=True, choices=["before", "after"])
    ap.add_argument("--selected", default=str(SELECTED))
    ap.add_argument("--base-url", default=BASE_URL)
    ap.add_argument("--attacks", nargs="*", default=CHAR_ATTACKS + ["paraphrase"],
                    choices=CHAR_ATTACKS + ["paraphrase"])
    ap.add_argument("--rates", nargs="*", type=float, default=list(RATES),
                    help="fraction of characters changed, default 0.05 0.10 0.20 0.40")
    ap.add_argument("--seeds", nargs="*", type=int, help="exact seeds to use, overrides --seed/--n-seeds")
    ap.add_argument("--seed", type=int, default=0, help="first seed; the next ones are seed+1, seed+2 ...")
    ap.add_argument("--n-seeds", type=int, default=len(SEEDS), help="how many seeds AI texts get (default 5)")
    ap.add_argument("--swap-rate", type=float, default=1.0, help="share of known words paraphrase swaps")
    ap.add_argument("--limit", type=int, help="only the first N texts of each label, for a quick test")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--resume", action="store_true", help="skip jobs already in the results file")
    ap.add_argument("--out", help="default security/evasion/results/<label>_raw.csv")
    args = ap.parse_args()

    selected = pd.read_csv(args.selected)
    is_ai = selected["label"].astype(str).str.strip().str.lower().isin(AI_LABELS)
    selected["label"] = is_ai.map({True: "ai", False: "human"})
    if args.limit:
        selected = selected.groupby("label", group_keys=False).head(args.limit)
    out = Path(args.out) if args.out else RESULTS / f"{args.label}_raw.csv"
    out.parent.mkdir(exist_ok=True)

    seeds = args.seeds or list(range(args.seed, args.seed + args.n_seeds))
    jobs = build_jobs(selected, args.attacks, args.rates, seeds, args.swap_rate)
    done = set()
    if args.resume and out.exists():
        prev = pd.read_csv(out)
        prev = prev[prev["error"].isna()]  # failed requests are tried again
        done = {key(*r) for r in prev[["id", "attack", "rate", "seed"]].itertuples(index=False)}
        prev.to_csv(out, index=False)
    else:
        with open(out, "w", newline="", encoding="utf-8") as fh:
            csv.DictWriter(fh, FIELDS).writeheader()
    todo = [j for j in jobs if key(j[0]["id"], j[1], j[2], j[3]) not in done]
    print(f"{len(selected)} texts, {len(jobs)} requests in total, {len(todo)} to send -> {out}")

    start, failed = time.time(), 0
    batch = 400
    with ThreadPoolExecutor(args.workers) as ex:
        for i in range(0, len(todo), batch):
            rows = list(ex.map(lambda j: run_one(j, args.base_url, args.swap_rate), todo[i:i + batch]))
            # appended batch by batch so a crash loses at most one batch
            with open(out, "a", newline="", encoding="utf-8") as fh:
                csv.DictWriter(fh, FIELDS).writerows(rows)
            failed += sum(r["error"] is not None for r in rows)
            n = min(i + batch, len(todo))
            rate = n / max(time.time() - start, 1e-9)
            print(f"  {n}/{len(todo)}  {rate:.0f} req/s  about {(len(todo) - n) / rate / 60:.0f} min left  "
                  f"failed {failed}", end="\r")
    print(f"\ndone in {(time.time() - start) / 60:.1f} min, {failed} failed requests"
          + (" (rerun with --resume to retry them)" if failed else ""))


if __name__ == "__main__":
    main()
