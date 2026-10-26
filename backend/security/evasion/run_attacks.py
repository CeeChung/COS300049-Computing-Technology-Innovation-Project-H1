# backend must be running first using `uvicorn app.main:app --reload`
# python backend/security/evasion/run_attacks.py 
# --selected data/selected.csv --base-url http://localhost:8000 --n-seeds 5

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from attacks import ATTACKS, apply_attack, paraphrase
from detect_client import detect

# attacks with signature (text, swap_rate, seed) use apply_attack()
# paraphrase attack with different signature (text, swap_rate, seed) -> str is handled separately
CHAR_ATTACKS = [n for n in ATTACKS if n != "paraphrase"]
RATES = (0.05, 0.10, 0.20, 0.40)

RESULTS_DIR = Path(__file__).resolve().parent / "results"
 
def build_variants(attack_names, rates, swap_rate):
    # (attack, rate, fn) where fn(text, seed) -> (attacked_text, n_changed or None)
    variants = []
    for name in attack_names:
        if name == "paraphrase":
            variants.append((
                name, swap_rate, lambda text, seed:
                    (paraphrase(text, swap_rate=swap_rate, seed=seed), None)
            ))
        else:
            for rate in rates:
                variants.append((
                    name, rate, lambda text, seed, n=name, r=rate:
                        apply_attack(n, text, r, seed)
                ))
    return variants
 
 
def run_attacks(selected, variants, base_url, workers=8, seeds=(0,)):
    # score original and attack variants of selected texts through detect().
    jobs = []
    for _, row in selected.iterrows():
        text = str(row["text"])
        base = {"id": row["id"], "label": row["label"], "n_chars": len(text)}
 
        jobs.append({
            **base,
            "seed": None,
            "attack": "original",
            "rate": 0.0,
            "n_changed": 0,
            "attacked_text": text
        })
 
        for seed in seeds:
            for name, rate, fn in variants:
                attacked, n_changed = fn(text, seed)
                jobs.append({
                    **base,
                    "seed": seed,
                    "attack": name,
                    "rate": rate,
                    "n_changed": n_changed,
                    "attacked_text": attacked
                })
 
    with ThreadPoolExecutor(workers) as ex:
        results = list(ex.map(lambda j: detect(j["attacked_text"], base_url), jobs))
    return pd.DataFrame([{**j, **r} for j, r in zip(jobs, results)])
 
 
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selected", default="data/selected.csv", help="sample of AI and human texts")
    ap.add_argument("--base-url", default="http://localhost:8000")
    ap.add_argument("--attacks", nargs="*", default=CHAR_ATTACKS + ["paraphrase"],
        choices=list(ATTACKS), help="default: all")
    ap.add_argument("--rates", nargs="*", type=float, default=list(RATES),
        help="fraction of characters, default 0.05 0.10 0.20 0.40")
    ap.add_argument("--swap-rate", type=float, default=1.0, help="paraphrase swap_rate")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--seed", type=int, default=0,
        help="value of first seed, and the following seeds are n+1")
    ap.add_argument("--n-seeds", type=int, default=5,
        help="number of seeds to generate")
    ap.add_argument("--out", default=str(RESULTS_DIR / "attack_results.csv"))
    args = ap.parse_args()
 
    seeds = list(range(args.seed, args.seed + args.n_seeds))
    selected = pd.read_csv(args.selected)
    variants = build_variants(args.attacks, args.rates, args.swap_rate)
    n_requests = len(selected) * (1 + len(variants) * len(seeds))
 
    print(f"{len(selected)} texts x (original + {len(variants)} attacked variants x {len(seeds)} seeds {seeds})")
    print(f"{n_requests} requests")
 
    out = run_attacks(selected, variants, args.base_url, args.workers, seeds)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.out, index=False)
    print(f"wrote {args.out} ({out['error'].notna().sum()} failed requests)")
 
 
if __name__ == "__main__":
    main()