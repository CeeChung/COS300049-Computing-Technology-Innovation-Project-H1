# shows which attacks the app's existing text cleaning already undoes, before any 2.8 defence
# no server needed, it calls clean.normalise_text directly, the same function every request goes through
# usage, from the backend folder:
#   python security/evasion/baseline_check.py
#   python security/evasion/baseline_check.py --selected security/evasion/data/selected.csv
# an attack that is "undone" never reaches the model, so its evasion rate in the before run is
# existing hygiene (NFKC + zero-width removal), not the defence being measured, and must be reported that way

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # backend folder, so app imports work

from app.ml.clean import normalise_text  # noqa: E402
from attacks import ATTACKS, apply_attack, paraphrase  # noqa: E402

RATES = (0.05, 0.10, 0.20, 0.40)

# used when no --selected file is given; any ordinary paragraphs work
SAMPLE_TEXTS = [
    "Artificial intelligence is transforming the way people work and learn. However, it also raises "
    "important questions about trust, fairness and accountability. Many experts believe that clear "
    "rules will help society use these tools in a beneficial way.",
    "The library opened a new study space last month. Students can book a room online, and the space "
    "stays open until midnight during exams. Staff think the change will help with the problem of "
    "crowded tables at the end of semester.",
    "Climate change affects farming in many regions. Farmers now use sensors to show soil moisture and "
    "plan watering more carefully. This approach saves water and can improve yields in dry years.",
]


def still_reaches_model(original, attacked):
    # true when the cleaned attacked text differs from the cleaned original, so the model sees the change
    return normalise_text(attacked) != normalise_text(original)


def main():
    ap = argparse.ArgumentParser(description="Which attacks survive the app's current text cleaning?")
    ap.add_argument("--selected", help="CSV with a text column; defaults to three built-in paragraphs")
    ap.add_argument("--limit", type=int, default=200, help="texts to check from the CSV")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    if args.selected:
        import pandas as pd
        texts = pd.read_csv(args.selected)["text"].astype(str).head(args.limit).tolist()
    else:
        texts = SAMPLE_TEXTS

    print(f"{len(texts)} texts, cleaning = clean.normalise_text (NFKC + zero-width/bidi subset removal)\n")
    print(f"{'attack':16} {'rate':>5}  {'still reaches model':>20}")
    for name in ATTACKS:
        if name == "paraphrase":
            hits = sum(still_reaches_model(t, paraphrase(t, swap_rate=1.0, seed=args.seed)) for t in texts)
            print(f"{name:16} {'-':>5}  {hits / len(texts):>19.0%}")
            continue
        for rate in RATES:
            hits = sum(still_reaches_model(t, apply_attack(name, t, rate, args.seed)[0]) for t in texts)
            print(f"{name:16} {rate:>5.2f}  {hits / len(texts):>19.0%}")

    print("\n0% = already undone by existing cleaning; report its before evasion rate as hygiene, not 2.8")
    print("100% = reaches the model unchanged by cleaning; this is what the 2.8 defence has to stop")


if __name__ == "__main__":
    main()
