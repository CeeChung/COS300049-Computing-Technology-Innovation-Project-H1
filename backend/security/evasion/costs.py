# what the 2.8 defence costs, measured rather than guessed
# usage, after both runs and evaluate.py for both labels, from the backend folder:
#   python security/evasion/costs.py
#   python security/evasion/costs.py --only multilingual   (after collect_multilingual.py)
# 1. clean texts: on all 17,592 Assignment 2 test texts, how many does the defence change at all,
#    and does the model's verdict change for any of those (scored offline with the real models)
# 2. speed: extra cleaning time per text, measured directly, plus the API latency of both runs
# 3. false positives: human texts flagged AI, before vs after
# 4. multilingual warnings: how often genuine non-English human texts trigger the warning
#    (texts go in data/multilingual_human.csv, written or collected by the team)
# writes results/costs.json

import argparse
import json
import re
import statistics
import sys
import time
import unicodedata
from pathlib import Path

import joblib
import pandas as pd

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[1]
sys.path.insert(0, str(BACKEND))  # so the app modules import

from app.ml import clean, features, phrases, scoring  # noqa: E402

from attacks import apply_attack  # noqa: E402

RESULTS = HERE / "results"
MULTILINGUAL = HERE / "data" / "multilingual_human.csv"
DEFAULT_DATA = HERE.parents[2] / "model-training" / "data" / "unified_clean.csv"

# the cleaning as it was before the defence, kept here word for word so the two can be compared
_OLD_HIDDEN = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u202a\u202b\u202c\u202d\u202e"), None)


def old_normalise(text):
    text = unicodedata.normalize("NFKC", str(text))
    text = text.translate(_OLD_HIDDEN)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def load_models():
    d = BACKEND / "models"
    doc, sent = joblib.load(d / "final_model.joblib"), joblib.load(d / "sentence_model.joblib")
    features.set_lexicon(phrases.load_lexicon(d / "phrase_lexicon.json"))
    return doc, sent


def verdict(text, doc, sent):
    masked, _ = clean.mask_pii(text)
    return scoring.score_text(masked, doc, sent, combine="blend", n_boot=1)["verdict"]


def clean_set_check(data_path):
    df = pd.read_csv(data_path, usecols=["text", "split"])
    texts = df.loc[df["split"] == "test", "text"].astype(str).tolist()
    changed = []
    for t in texts:
        old, new = old_normalise(t), clean.normalise_text(t)
        if old != new:
            changed.append((old, new))
    doc, sent = load_models()
    flipped = sum(verdict(o, doc, sent) != verdict(n, doc, sent) for o, n in changed)
    return {
        "test_texts": len(texts),
        "texts_changed_by_defence": len(changed),
        "texts_unchanged_pct": round(100 * (1 - len(changed) / len(texts)), 3),
        "verdict_flips_among_changed": flipped,
        "verdicts_unchanged_pct": round(100 * (1 - flipped / len(texts)), 3),
        "target_pct": 99.9,
    }


def speed_check(sample_texts):
    # median time to clean one text, before vs after, on clean and on attacked copies
    def timed(fn, texts):
        out = []
        for t in texts:
            start = time.perf_counter()
            fn(t)
            out.append((time.perf_counter() - start) * 1000)
        return round(statistics.median(out), 3)

    attacked = [apply_attack("mixed", t, 0.2, 0)[0] for t in sample_texts]
    result = {
        "clean_text_ms_before": timed(old_normalise, sample_texts),
        "clean_text_ms_after": timed(clean.normalise_text, sample_texts),
        "attacked_text_ms_before": timed(old_normalise, attacked),
        "attacked_text_ms_after": timed(clean.normalise_text, attacked),
    }
    for label in ("before", "after"):
        raw = RESULTS / f"{label}_raw.csv"
        if raw.exists():
            ms = pd.read_csv(raw, usecols=["ms"])["ms"]
            result[f"api_ms_median_{label}"] = round(float(ms.median()), 1)
    return result


def false_positives():
    out = {}
    for label in ("before", "after"):
        f = RESULTS / f"{label}_false_positives.csv"
        if f.exists():
            fps = pd.read_csv(f)
            base = fps[fps["attack"] == "original"].iloc[0]
            out[f"human_fp_unchanged_{label}"] = round(float(base["false_positive_rate"]) * 100, 2)
            out[f"human_fp_under_attack_max_{label}"] = round(float(fps["false_positive_rate"].max()) * 100, 2)
    return out


def multilingual_check():
    if not MULTILINGUAL.exists() or pd.read_csv(MULTILINGUAL).empty:
        return {"note": f"add genuine non-English human texts to {MULTILINGUAL.name} to measure this"}
    df = pd.read_csv(MULTILINGUAL)
    doc, sent = load_models()

    def summarise(texts):
        counts = [clean.normalise_with_report(t)[1] for t in texts]
        warned = sum(c >= clean.WARN_AT for c in counts)
        changed = [t for t in texts if old_normalise(t) != clean.normalise_text(t)]
        # a changed text only matters if the verdict changes too
        flips = sum(verdict(old_normalise(t), doc, sent) != verdict(clean.normalise_text(t), doc, sent) for t in changed)
        return {
            "texts": len(texts),
            "warned": warned,
            "warning_rate_pct": round(100 * warned / len(texts), 1),
            "texts_changed": len(changed),
            "verdict_flips": flips,
        }

    out = summarise(df["text"].astype(str).tolist())
    # native = whole paragraphs in other scripts; quoted = English quoting a name in its own script
    if "group" in df.columns:
        out["by_group"] = {g: summarise(part["text"].astype(str).tolist()) for g, part in df.groupby("group")}
    return out


def main():
    ap = argparse.ArgumentParser(description="Measure what the evasion defence costs.")
    ap.add_argument("--data", default=str(DEFAULT_DATA), help="Assignment 2 unified_clean.csv")
    ap.add_argument("--only", choices=["multilingual"],
                    help="rerun one check and keep the other results already in costs.json")
    args = ap.parse_args()

    if not hasattr(clean, "normalise_with_report"):
        sys.exit("the defence is not in app/ml/clean.py yet; run this after it is added")

    if args.only == "multilingual":
        path = RESULTS / "costs.json"
        report = json.loads(path.read_text()) if path.exists() else {}
        report["multilingual"] = multilingual_check()
        path.write_text(json.dumps(report, indent=2))
        print(json.dumps(report["multilingual"], indent=2))
        return

    report = {}
    if Path(args.data).exists():
        print("1/4 clean test texts (takes a minute) ...")
        report["clean_set"] = clean_set_check(args.data)
    else:
        print(f"1/4 skipped: {args.data} not found")
    print("2/4 speed ...")
    sample = pd.read_csv(HERE / "data" / "selected.csv")["text"].astype(str).head(200).tolist()
    report["speed"] = speed_check(sample)
    print("3/4 false positives ...")
    report["false_positives"] = false_positives()
    print("4/4 multilingual warnings ...")
    report["multilingual"] = multilingual_check()

    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "costs.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
