# collected_test.py - test the final detector on texts collected by hand from current chatbots
# and from humans (the "evaluation that tries to break your own model" part of the brief).
#
# Put the files in one folder, named   <label>__<source>__<anything>.<ext>
#   ai__gemini__essay1.md      ai__chatgpt__eli5.txt      ai__claude__answer.docx
#   human__reddit2019__01.txt  human__myessay2021__02.pdf  ai__gemini__screenshot.png
# Any input type works (txt, md, html, docx, pdf, png/jpg) - every file goes through the input layer.
#
# run from the repo root:  python Modelling/collected_test.py --folder data/tests_collect

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

import common as C
import input_adapters as ia
from scoring import score_text


def load_folder(folder):
    rows = []
    for p in sorted(Path(folder).iterdir()):
        if p.suffix.lower() not in ia.SUPPORTED:
            continue
        parts = p.stem.split("__")
        if len(parts) < 2 or parts[0].lower() not in ("ai", "human"):
            print(f"  skipped {p.name}: name must start with ai__<source>__ or human__<source>__")
            continue
        rows.append({"file": p.name, "label": int(parts[0].lower() == "ai"), "source": parts[1], "path": p})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser(description="Score hand-collected texts (current chatbots vs humans).")
    ap.add_argument("--folder", default="data/tests_collect")
    ap.add_argument("--model", default=C.FINAL_MODEL)
    ap.add_argument("--sentence-model", default="models/sentence_model.joblib")
    ap.add_argument("--out", default="models/collected_test.csv")
    args = ap.parse_args()

    files = load_folder(args.folder)
    if files.empty:
        raise SystemExit(f"no usable files in {args.folder} (see the naming rule at the top of this script)")
    doc_b = C.load_bundle(args.model)
    sent_b = C.load_bundle(args.sentence_model) if Path(args.sentence_model).exists() else None

    rows = []
    for _, f in files.iterrows():
        inp = ia.load_input(f["path"])
        r = score_text(inp["text"], doc_b, sent_b)
        rows.append({"file": f["file"], "label": f["label"], "source": f["source"],
                     "format": Path(f["file"]).suffix.lower(), "words": r["n_tokens"],
                     "p_ai": r["doc_prob"], "ci_low": r["ci_low"], "ci_high": r["ci_high"],
                     "verdict": r["verdict"], "correct": int((r["doc_prob"] >= 0.5) == bool(f["label"])),
                     "input_steps": " -> ".join(inp["steps"])})
    res = pd.DataFrame(rows)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    res.round(3).to_csv(args.out, index=False)

    print(res[["file", "p_ai", "ci_low", "ci_high", "verdict", "correct"]].round(2).to_string(index=False))
    print("\n=== by source ===")
    print(res.groupby(["label", "source"]).agg(n=("p_ai", "size"), mean_p_ai=("p_ai", "mean"),
                                               correct=("correct", "mean")).round(2).to_string())
    if res["label"].nunique() == 2:
        m = C.scores(res["label"].to_numpy(), res["p_ai"].to_numpy())
        print("\noverall: " + "  ".join(f"{k}={v:.3f}" for k, v in m.items()))
    print(f"\nsaved {args.out}")


if __name__ == "__main__":
    main()
