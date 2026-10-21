# python "Data processing/select_samples.py" --n 500 --csv data/unified_clean.csv 
# Scorer flags:
# --scorer predict # select texts that are predicted as AI or Human
# --scorer none # selects text based on raw classification in the dataset
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
AI_LABELS = {"ai", "1", "generated", "machine", "llm", "true", "1.0"}


def score_with_predict(df, predict_path, model_args):
    # uses Modelling/predict.py to return df
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp, "in.csv"), Path(tmp, "out.csv")
        df.to_csv(src, index=False)
        cmd = [sys.executable, str(predict_path), "--csv", str(src), "--out", str(dst), *model_args]
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if proc.returncode != 0:
            sys.exit(f"predict.py failed:\n{proc.stdout}\n{proc.stderr}")
        scored = pd.read_csv(dst)
    if len(scored) != len(df):
        sys.exit(f"predict.py returned {len(scored)} rows for {len(df)} texts")
    return scored


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--scorer", choices=["predict", "none"], default="predict",
                   help="predict: keep only AI texts that Modelling/predict.py flags as AI;"
                        "none: blind random selection, no scoring")
    ap.add_argument("--predict-path", default=str(ROOT / "Modelling" / "predict.py"))
    ap.add_argument("--model", help="passed to predict.py --model")
    ap.add_argument("--sentence-model", help="passed to predict.py --sentence-model")
    ap.add_argument("--combine", choices=["blend", "mean", "doc"], help="passed to predict.py --combine")
    ap.add_argument("--boot", type=int, help="passed to predict.py --boot")
    ap.add_argument("--ai-verdict", default="ai", help="verdict value that counts as 'flagged as AI'")
    ap.add_argument("--n", type=int, default=500)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="data/selected.csv")
    a = ap.parse_args()

    df = pd.read_csv(a.csv, sep=None, engine="python")
    df = df[df["split"].astype(str).str.lower() == "test"]
    is_ai = df["label"].astype(str).str.strip().str.lower().isin(AI_LABELS)
    ai = df[is_ai].sample(frac=1, random_state=a.seed)    # shuffled
    human = df[~is_ai].sample(frac=1, random_state=a.seed)
    print(f"test split: {len(ai)} AI, {len(human)} human")

    if a.scorer == "none": # blind selection
        ai_sel, human_sel = ai.head(a.n), human.head(a.n)
    else: # scored selection
        model_args = []
        for flag, val in (("--model", a.model), ("--sentence-model", a.sentence_model),
                          ("--combine", a.combine), ("--boot", a.boot)):
            if val is not None:
                model_args += [flag, str(val)]

        # AI: score shuffled texts in batches until n of them are flagged as AI
        flagged, pos, n_flagged = [], 0, 0
        while n_flagged < a.n and pos < len(ai):
            scored = score_with_predict(ai.iloc[pos: pos + a.n], a.predict_path, model_args)
            pos += a.n
            hit = scored[scored["verdict"].astype(str).str.lower() == a.ai_verdict]
            flagged.append(hit)
            n_flagged += len(hit)
            print(f"  checked {min(pos, len(ai))} AI texts, {n_flagged} flagged as AI")
        ai_sel = pd.concat(flagged).head(a.n) if flagged else ai.head(0)
        if len(ai_sel) < a.n:
            print(f"WARNING: only {len(ai_sel)} AI texts were flagged as AI (wanted {a.n})")

        # HUMAN: first n of the shuffled human texts
        human_sel = score_with_predict(human.head(a.n), a.predict_path, model_args)

    out = pd.concat([ai_sel, human_sel], ignore_index=True)
    out.to_csv(a.out, index=False)
    print(f"wrote {a.out}: {len(ai_sel)} AI + {len(human_sel)} human (scorer: {a.scorer})")


if __name__ == "__main__":
    main()