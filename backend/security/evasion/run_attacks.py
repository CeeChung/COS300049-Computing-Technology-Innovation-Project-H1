# python backend/security/evasion/run_attacks.py --selected data/selected.csv --base-url http://127.0.0.1:8000
# keep --workers at 2: the server runs 2 jobs and queues 4, extra requests get 503 and must be retried

import argparse
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from attacks import ATTACKS, DEFAULT_ATTACKS, apply_attack, paraphrase
from detect_client import detect

# attacks with signature (text, swap_rate, seed) use apply_attack()
# paraphrase attack with different signature (text, swap_rate, seed) -> str is handled separately
CHAR_ATTACKS = DEFAULT_ATTACKS
RATES = (0.05, 0.10, 0.20, 0.40)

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


def run_attacks(selected, variants, base_url, workers=2, seed=0):
    # score original and attack variants of selected texts through detect()."""
    jobs = []
    for _, row in selected.iterrows():
        text = str(row["text"])
        base = {"id": row["id"], "label": row["label"], "n_chars": len(text)}
        
        jobs.append({
            **base,
            "attack": "original",
            "rate": 0.0,
            "n_changed": 0,
            "attacked_text": text
        })
        
        for name, rate, fn in variants:
            attacked, n_changed = fn(text, seed)
            jobs.append({
                **base,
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
    ap.add_argument("--base-url", default="http://127.0.0.1:8000")
    ap.add_argument("--attacks", nargs="*", default=CHAR_ATTACKS + ["paraphrase"],
        choices=list(ATTACKS), help="default: all")
    ap.add_argument("--rates", nargs="*", type=float, default=list(RATES),
        help="fraction of characters, default 0.05 0.10 0.20 0.40")
    ap.add_argument("--swap-rate", type=float, default=1.0, help="paraphrase swap_rate")
    ap.add_argument("--workers", type=int, default=2, help="parallel requests, match the server's 2 workers")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="data/attack_results.csv")
    args = ap.parse_args()

    selected = pd.read_csv(args.selected)
    variants = build_variants(args.attacks, args.rates, args.swap_rate)
    n_variants = len(variants) + 1
    
    print(f"{len(selected)} texts x {n_variants} variants (original + {len(variants)} attacked)")
    print(f"{len(selected) * n_variants} requests") 

    out = run_attacks(selected, variants, args.base_url, args.workers, args.seed)
    out.to_csv(args.out, index=False)
    print(f"wrote {args.out} ({out['error'].notna().sum()} failed requests)")


if __name__ == "__main__":
    main()