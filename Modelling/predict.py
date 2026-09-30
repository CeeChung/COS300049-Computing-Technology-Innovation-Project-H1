# predict.py - score new text with the saved final model.
#
#   python Modelling/predict.py --text "Paste a paragraph here."          (markdown / HTML detected)
#   python Modelling/predict.py --file essay.docx --html figures/essay_scored.html
#   --file accepts .txt .md .html .docx .pdf and images (.png .jpg ...) via the input layer
#   python Modelling/predict.py --csv new_texts.csv --out predictions.csv   (needs a 'text' column)

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

import common as C
import input_adapters as ia
from scoring import score_text, to_html


def main():
    ap = argparse.ArgumentParser(description="Score text as human- or AI-written.")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--text", help="text to score")
    src.add_argument("--file", help="file to score: .txt .md .html .docx .pdf .png .jpg")
    src.add_argument("--csv", help="CSV with a 'text' column (batch mode)")
    ap.add_argument("--model", default=C.FINAL_MODEL)
    ap.add_argument("--sentence-model", default="models/sentence_model.joblib")
    ap.add_argument("--combine", choices=["blend", "mean", "doc"], default="blend",
                    help="how sentence scores become the document score")
    ap.add_argument("--html", help="write a colour-coded page for a single text")
    ap.add_argument("--json", action="store_true", help="print the full result as JSON")
    ap.add_argument("--out", default="predictions.csv", help="batch output (with --csv)")
    ap.add_argument("--boot", type=int, default=200, help="bootstrap resamples for the range")
    args = ap.parse_args()

    if not Path(args.model).exists():
        sys.exit(f"model not found: {args.model} - run Modelling/train_models.py first")
    bundle = C.load_bundle(args.model)
    sent = C.load_bundle(args.sentence_model) if Path(args.sentence_model).exists() else None
    if sent is None:
        print("note: no sentence model found - sentences are scored with the document model")
    score = lambda t: score_text(t, bundle, sent, combine=args.combine, n_boot=args.boot)

    if args.csv:
        df = pd.read_csv(args.csv)
        res = [score(ia.load_input(t)["text"]) for t in df["text"].astype(str)]
        keep = ["doc_prob", "ci_low", "ci_high", "verdict", "n_sentences", "short_text_warning"]
        df = pd.concat([df, pd.DataFrame([{k: r[k] for k in keep} for r in res])], axis=1)
        df.to_csv(args.out, index=False)
        print(df["verdict"].value_counts().to_string())
        print(f"saved {len(df):,} predictions to {args.out}")
        return

    # every input type goes through the same input layer -> one clean text format
    loaded = ia.load_input(args.text if args.text else Path(args.file))
    text = loaded["text"]
    print("input: " + " -> ".join(loaded["steps"]))
    for n in loaded["notes"]:
        print("note: " + n)
    r = score(text)
    if args.json:
        print(json.dumps(r, indent=2))
    else:
        print(f"P(AI) = {r['doc_prob']:.3f}  (95% range {r['ci_low']:.3f}-{r['ci_high']:.3f})  "
              f"-> {r['verdict']}  [{r['model']}]")
        if r["short_text_warning"]:
            print("warning: text is shorter than the training minimum - score is unreliable")
        for i, s in enumerate(r["sentences"], 1):
            print(f"  {i:>3}. {s['prob']:.2f}  {s['text'][:90]}")
    if args.html:
        Path(args.html).parent.mkdir(parents=True, exist_ok=True)
        Path(args.html).write_text(to_html(text, r), encoding="utf-8")
        print(f"colour-coded page: {args.html}")


if __name__ == "__main__":
    main()
