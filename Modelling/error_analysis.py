# error_analysis.py - P3: where does the final model fail, and what do its mistakes have in common?
# Produces the confusion matrix, error rates by source / model family / length, a group-level
# feature comparison of errors vs correct predictions, and a hand-inspection sheet of
# the most confident false positives and false negatives.
#
# run from the repo root (after train_models.py):  python Modelling/error_analysis.py

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix

import common as C


def predict_test(bundle, features_csv, text_csv):
    df = pd.read_csv(features_csv)
    test = df[df["split"] == "test"].reset_index(drop=True)
    train = df[df["split"] == "train"]
    test["p_ai"] = bundle["model"].predict_proba(C.to_matrix(test, bundle["feature_cols"]))[:, 1]
    test["pred"] = (test["p_ai"] >= bundle["threshold"]).astype(int)
    # the four outcomes of the confusion matrix, AI = positive class
    test["outcome"] = np.select(
        [(test.label == 1) & (test.pred == 1), (test.label == 0) & (test.pred == 0),
         (test.label == 0) & (test.pred == 1)], ["TP", "TN", "FP"], "FN")
    test["family"] = test["generator"].map(C.family)
    # the raw text is only needed for the hand-inspection sheet
    text = pd.read_csv(text_csv, usecols=["id", "text"])
    test = test.merge(text, on="id", how="left")
    return test, train


# ---------- figures ----------

def fig_confusion(test, out):
    plt = C.plot_setup()
    cm = confusion_matrix(test["label"], test["pred"], labels=[0, 1])
    rate = cm / cm.sum(axis=1, keepdims=True)
    fig, ax = plt.subplots(figsize=(3.8, 3.3))
    ax.imshow(rate, cmap="Blues", vmin=0, vmax=1)
    for i in range(2):
        for j in range(2):
            ax.text(j, i, f"{cm[i, j]:,}\n({rate[i, j]:.1%})", ha="center", va="center",
                    color="white" if rate[i, j] > 0.5 else C.INK, fontsize=9)
    ax.set_xticks([0, 1], ["Human", "AI"]); ax.set_yticks([0, 1], ["Human", "AI"])
    ax.set_xlabel("Predicted"); ax.set_ylabel("Actual"); ax.grid(False)
    ax.set_title("Confusion matrix (test split, row %)")
    C.save_fig(fig, out, "fig_confusion_matrix")


def error_tables(test):
    # human texts can only be FPs, AI texts only FNs -> report each as its own rate
    hum, ai = test[test.label == 0], test[test.label == 1]
    by_source = pd.DataFrame({
        "false_positive_rate": hum.groupby("dataset")["pred"].mean(),
        "false_negative_rate": 1 - ai.groupby("dataset")["pred"].mean(),
        "n_human": hum.groupby("dataset").size(), "n_ai": ai.groupby("dataset").size()})
    by_family = (ai.groupby("family")
                 .agg(n=("pred", "size"), recall=("pred", "mean"))
                 .assign(false_negative_rate=lambda d: 1 - d["recall"])
                 .sort_values("false_negative_rate", ascending=False))
    # length quintiles: short texts give the style features less to measure
    test = test.assign(length_bin=pd.qcut(test["n_tokens"], 5, duplicates="drop"))
    by_length = test.groupby("length_bin", observed=True).apply(
        lambda d: pd.Series({"error_rate": (d["pred"] != d["label"]).mean(),
                             "fpr": (d[d.label == 0]["pred"] == 1).mean(),
                             "fnr": (d[d.label == 1]["pred"] == 0).mean(), "n": len(d)}))
    return by_source, by_family, by_length


def fig_where_it_fails(by_source, by_family, by_length, out):
    plt = C.plot_setup()
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.2), gridspec_kw={"width_ratios": [0.8, 1.2, 1.2]})
    a = axes[0]
    x = np.arange(len(by_source))
    a.bar(x - 0.2, by_source["false_positive_rate"], 0.4, color=C.HUMAN, label="Human flagged as AI (FPR)")
    a.bar(x + 0.2, by_source["false_negative_rate"], 0.4, color=C.AI, label="AI missed (FNR)")
    a.set_xticks(x, by_source.index); a.set_ylabel("Error rate"); a.set_title("By source")
    a.set_ylim(0, by_source[["false_positive_rate", "false_negative_rate"]].to_numpy().max() * 1.45)
    a.legend(fontsize=7, loc="upper left")
    b = axes[1]
    f = by_family[by_family["n"] >= 20]
    b.barh(f.index[::-1], f["false_negative_rate"][::-1], color=C.AI)
    for i, (r, n) in enumerate(zip(f["false_negative_rate"][::-1], f["n"][::-1])):
        b.text(r + 0.005, i, f"{r:.1%} (n={n:,})", va="center", fontsize=7)
    b.set_xlabel("Share of AI text missed"); b.set_title("By generator family")
    c = axes[2]
    labels = [f"{int(iv.left)}-{int(iv.right)}" for iv in by_length.index]
    c.plot(labels, by_length["fpr"], "o-", color=C.HUMAN, label="FPR")
    c.plot(labels, by_length["fnr"], "o-", color=C.AI, label="FNR")
    c.set_xlabel("Text length (tokens, quintiles)"); c.set_title("By length")
    c.tick_params(axis="x", labelsize=7); c.legend(fontsize=7)
    fig.suptitle("Where the final model fails", y=1.02)
    fig.tight_layout()
    C.save_fig(fig, out, "fig_error_breakdown")


def group_profile(test, cols):
    # standardised mean difference (Cohen's d style): how an error group differs from the
    # correctly-classified texts of the SAME class -> what the mistakes have in common
    def d(a, b):
        sd = np.sqrt((a[cols].var() + b[cols].var()) / 2).replace(0, np.nan)
        return (a[cols].mean() - b[cols].mean()) / sd
    return pd.DataFrame({"FP_vs_TN": d(test[test.outcome == "FP"], test[test.outcome == "TN"]),
                         "FN_vs_TP": d(test[test.outcome == "FN"], test[test.outcome == "TP"])})


def fig_profile(prof, out, top=8):
    plt = C.plot_setup()
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
    for ax, col, title, colour in [
            (axes[0], "FP_vs_TN", "False positives vs correct human texts", C.HUMAN),
            (axes[1], "FN_vs_TP", "False negatives vs caught AI texts", C.AI)]:
        s = prof[col].dropna()
        s = s.reindex(s.abs().sort_values().index[-top:])
        ax.barh([C.NICE.get(f, f) for f in s.index], s.values,
                color=[colour if v > 0 else C.GRID for v in s.values], edgecolor=C.INK2, lw=0.4)
        ax.axvline(0, color=C.INK2, lw=0.8)
        ax.set_xlabel("Standardised difference (d)"); ax.set_title(title)
    fig.tight_layout()
    C.save_fig(fig, out, "fig_error_profile")


# ---------- hand-inspection sheet ----------

def misleading_features(row, cols, mu, sd, k=3):
    # which features look like the WRONG class: distance from own-class mean, signed towards the other class
    true_c, other = row["label"], 1 - row["label"]
    z = (row[cols].astype(float) - mu[true_c]) / sd[true_c].replace(0, np.nan)
    toward = np.sign(mu[other] - mu[true_c])
    score = (z * toward).dropna().sort_values(ascending=False).head(k)
    return "; ".join(f"{C.NICE.get(f, f)}={row[f]:.3g} (human avg {mu[0][f]:.3g}, AI avg {mu[1][f]:.3g})"
                     for f in score.index)


def pick_cases(test, n, how, seed=42):
    fp, fn = test[test.outcome == "FP"], test[test.outcome == "FN"]
    if how == "confident":
        # most confident mistakes are the most informative: the model was sure and wrong
        return fp.nlargest(n, "p_ai"), fn.nsmallest(n, "p_ai")
    return fp.sample(min(n, len(fp)), random_state=seed), fn.sample(min(n, len(fn)), random_state=seed)


def write_sheet(cases, cols, train, other_preds, path, excerpt=700):
    mu = {c: train[train.label == c][cols].mean() for c in (0, 1)}
    sd = {c: train[train.label == c][cols].std() for c in (0, 1)}
    lines, rows = ["# Error analysis - hand-inspection sheet", "",
                   "Fill in the *Notes* line for each case, then summarise the shared patterns in the report.", ""], []
    for title, df in cases:
        lines += [f"## {title} ({len(df)})", ""]
        for i, (_, r) in enumerate(df.iterrows(), 1):
            mis = misleading_features(r, cols, mu, sd)
            also = ""
            if other_preds is not None and r["id"] in other_preds.index:
                o = other_preds.loc[r["id"]]
                # how many OTHER models also got it wrong: all wrong = the text itself is ambiguous
                wrong = int(((o >= 0.5).astype(int) != r["label"]).sum())
                also = f" | also wrong in {wrong}/{len(o)} other models"
            text = str(r["text"]).replace("\n", " ")
            lines += [f"### {i}. `{r['id']}`",
                      f"- source: {r['dataset']} | domain: {r['domain']} | generator: {r['generator']} "
                      f"| tokens: {r['n_tokens']} | P(AI) = {r['p_ai']:.3f}{also}",
                      f"- looks like the other class on: {mis}",
                      f"> {text[:excerpt]}{'...' if len(text) > excerpt else ''}",
                      "- Notes: ", ""]
            rows.append({"case": title, "id": r["id"], "dataset": r["dataset"], "domain": r["domain"],
                         "generator": r["generator"], "n_tokens": r["n_tokens"], "p_ai": r["p_ai"],
                         "misleading_features": mis, "text": r["text"]})
    Path(path).write_text("\n".join(lines), encoding="utf-8")
    pd.DataFrame(rows).to_csv(Path(path).with_suffix(".csv"), index=False)


def main():
    ap = argparse.ArgumentParser(description="Error analysis of the final model on the test split.")
    ap.add_argument("--model", default=C.FINAL_MODEL)
    ap.add_argument("--features", default="data/features.csv")
    ap.add_argument("--text", default="data/unified_clean.csv")
    ap.add_argument("--n", type=int, default=10, help="cases per error type")
    ap.add_argument("--pick", choices=["confident", "random"], default="confident")
    ap.add_argument("--out", default="models")
    ap.add_argument("--figures", default="figures")
    args = ap.parse_args()

    bundle = C.load_bundle(args.model)
    cols = bundle["feature_cols"]
    test, train = predict_test(bundle, args.features, args.text)
    print(f"final model: {bundle['name']} | test rows: {len(test):,}")
    print(test["outcome"].value_counts().to_string())

    fig_confusion(test, args.figures)
    by_source, by_family, by_length = error_tables(test)
    fig_where_it_fails(by_source, by_family, by_length, args.figures)
    prof = group_profile(test, cols)
    fig_profile(prof, args.figures)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    by_source.round(4).to_csv(out / "errors_by_source.csv")
    by_family.round(4).to_csv(out / "errors_by_family.csv")
    by_length.round(4).to_csv(out / "errors_by_length.csv")
    prof.round(3).to_csv(out / "error_feature_profile.csv")

    preds_path = out / "test_predictions.csv"
    other = None
    if preds_path.exists():
        p = pd.read_csv(preds_path).set_index("id").drop(columns=["label"])
        other = p.drop(columns=[bundle["name"]], errors="ignore")
    fp, fn = pick_cases(test, args.n, args.pick)
    write_sheet([("False positives - human text flagged as AI", fp),
                 ("False negatives - AI text that passed as human", fn)],
                cols, train, other, out / "error_cases.md")

    print("\n=== by source ===\n" + by_source.round(4).to_string())
    print("\n=== AI missed, by generator family ===\n" + by_family.round(4).to_string())
    print("\n=== by length ===\n" + by_length.round(4).to_string())
    print("\n=== what errors have in common (|d| largest) ===")
    for col in prof:
        s = prof[col].dropna()
        print(f"{col}: " + ", ".join(f"{k} {v:+.2f}" for k, v in s.reindex(s.abs().sort_values().index[-5:][::-1]).items()))
    print(f"\nhand-inspection sheet: {out / 'error_cases.md'} (+ .csv)")


if __name__ == "__main__":
    main()
