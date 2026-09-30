# sentence_experiment.py - P3 extra experiment: how should sentence scores become one document
# score, and is the confidence range meaningful?
#   1) aggregation : doc model vs mean / median / maximum / share of AI sentences vs blend
#   2) confidence  : when the range excludes 0.5 ("confident"), how often is the verdict right?
#   3) mixed text  : splice a human half and an AI half - do sentence scores find the AI part?
#
# run from the repo root (after train_models.py and sentence_model.py):
#   python Modelling/sentence_experiment.py

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

import common as C
from scoring import split_sentences, windows_for, _proba, to_html, score_text


def sample_docs(df, n, seed):
    # stratify by source x label so both datasets and both classes are represented
    test = df[df["split"] == "test"]
    per = max(1, n // 4)
    return (test.sample(frac=1, random_state=seed).groupby(["dataset", "label"]).head(per)
            .reset_index(drop=True))


def run_doc(text, doc_b, sent_b, n_boot, doc_boot, rng):
    sents = [s for _, _, s in split_sentences(text)]
    n = len(sents)
    doc_p = float(_proba(doc_b, [text])[0])
    sp = _proba(sent_b, windows_for(sents)) if n else np.array([doc_p])
    boot_means = sp[rng.integers(0, len(sp), (n_boot, len(sp)))].mean(axis=1)
    # the Week 4 question: mean, maximum and fraction-above-threshold behave differently
    r = {"doc": doc_p, "mean": sp.mean(), "median": np.median(sp), "max": sp.max(),
         "share_ai": (sp >= 0.5).mean(), "blend": (doc_p + sp.mean()) / 2, "n_sent": n}
    for mode, dist in [("mean", boot_means), ("blend", (doc_p + boot_means) / 2)]:
        r[f"{mode}_lo"], r[f"{mode}_hi"] = np.percentile(dist, [2.5, 97.5])
    r["doc_lo"] = r["doc_hi"] = doc_p
    if doc_boot and n >= 5:
        keep = max(3, int(0.8 * n))
        subs = [" ".join(sents[j] for j in sorted(rng.choice(n, keep, replace=False))) for _ in range(doc_boot)]
        r["doc_lo"], r["doc_hi"] = np.percentile(_proba(doc_b, subs), [2.5, 97.5])
    return r, sp


def confidence_table(res, y):
    rows = []
    for mode in ("doc", "mean", "blend"):
        lo = np.minimum(res[f"{mode}_lo"], res[mode])
        hi = np.maximum(res[f"{mode}_hi"], res[mode])
        confident = (lo >= 0.5) | (hi < 0.5)
        pred = (res[mode] >= 0.5).astype(int)
        rows.append({"score": mode,
                     "share_confident": confident.mean(),
                     "acc_when_confident": (pred[confident] == y[confident]).mean(),
                     "acc_when_uncertain": (pred[~confident] == y[~confident]).mean() if (~confident).any() else np.nan,
                     "mean_range_width": (hi - lo).mean()})
    return pd.DataFrame(rows).set_index("score")


def mixed_docs(df, n, doc_b, sent_b, seed):
    # realistic misuse: a student writes part of an essay and pastes the rest from a chatbot
    rng = np.random.default_rng(seed)
    test = df[(df["split"] == "test") & (df["dataset"] == "daigt_v2")]
    hum, ai = test[test.label == 0].sample(n, random_state=seed), test[test.label == 1].sample(n, random_state=seed + 1)
    aucs, example = [], None
    for h, a in zip(hum["text"], ai["text"]):
        hs = [s for _, _, s in split_sentences(h)][:6]
        as_ = [s for _, _, s in split_sentences(a)][:6]
        if len(hs) < 3 or len(as_) < 3:
            continue
        human_first = rng.random() < 0.5  # random order so position can't give the answer away
        sents = hs + as_ if human_first else as_ + hs
        truth = np.array([0] * len(hs) + [1] * len(as_) if human_first else [1] * len(as_) + [0] * len(hs))
        sp = _proba(sent_b, windows_for(sents))
        aucs.append(roc_auc_score(truth, sp))
        if example is None:
            example = " ".join(sents)
    return np.array(aucs), example


def fig_summary(agg, conf, sp_h, sp_a, out):
    plt = C.plot_setup()
    fig, axes = plt.subplots(1, 3, figsize=(11.5, 3.2))
    a = axes[0]
    x = np.arange(len(agg))
    a.bar(x - 0.2, agg["roc_auc"], 0.4, color=C.INK2, label="ROC-AUC")
    a.bar(x + 0.2, agg["f1"], 0.4, color=C.AI, label="F1 @ 0.5")
    a.set_xticks(x, agg.index, fontsize=8); a.set_ylim(0.5, 1.08); a.set_yticks(np.arange(0.5, 1.01, 0.1))
    a.legend(fontsize=7, loc="upper center", ncol=2)
    a.set_title("Turning sentence scores into a document score")
    b = axes[1]
    x = np.arange(len(conf))
    b.bar(x - 0.2, conf["acc_when_confident"], 0.4, color=C.HUMAN, label="accuracy, range excludes 0.5")
    b.bar(x + 0.2, conf["acc_when_uncertain"], 0.4, color=C.GRID, edgecolor=C.INK2, lw=0.4,
          label="accuracy, range spans 0.5")
    b.set_xticks(x, [f"{m}\n{s:.0%} confident" for m, s in zip(conf.index, conf["share_confident"])], fontsize=8)
    b.set_ylim(0.5, 1.12); b.set_yticks(np.arange(0.5, 1.01, 0.1)); b.legend(fontsize=7, loc="upper center", ncol=2)
    b.set_title("Is the confidence range meaningful?")
    c = axes[2]
    bins = np.linspace(0, 1, 26)
    c.hist(sp_h, bins, color=C.HUMAN, alpha=0.6, density=True, label="sentences in human texts")
    c.hist(sp_a, bins, color=C.AI, alpha=0.6, density=True, label="sentences in AI texts")
    c.set_xlabel("Sentence score P(AI)"); c.legend(fontsize=7); c.set_title("Sentence-level scores")
    fig.tight_layout()
    C.save_fig(fig, out, "fig_sentence_scoring")


def main():
    ap = argparse.ArgumentParser(description="Aggregation + confidence-range experiment.")
    ap.add_argument("--text", default="data/unified_clean.csv")
    ap.add_argument("--model", default=C.FINAL_MODEL)
    ap.add_argument("--sentence-model", default="models/sentence_model.joblib")
    ap.add_argument("--n", type=int, default=800, help="test documents to score")
    ap.add_argument("--boot", type=int, default=200)
    ap.add_argument("--doc-boot", type=int, default=40, help="re-scorings for the doc-model range (slow)")
    ap.add_argument("--mixed", type=int, default=200, help="spliced human+AI documents")
    ap.add_argument("--out", default="models")
    ap.add_argument("--figures", default="figures")
    args = ap.parse_args()

    doc_b, sent_b = C.load_bundle(args.model), C.load_bundle(args.sentence_model)
    df = pd.read_csv(args.text, usecols=["id", "text", "label", "split", "dataset"])
    docs = sample_docs(df, args.n, seed=42)
    rng = np.random.default_rng(0)
    rows, sp_h, sp_a = [], [], []
    for i, (t, y) in enumerate(zip(docs["text"], docs["label"])):
        r, sp = run_doc(str(t), doc_b, sent_b, args.boot, args.doc_boot, rng)
        rows.append(r)
        (sp_a if y == 1 else sp_h).extend(sp.tolist())
        if (i + 1) % 100 == 0:
            print(f"  scored {i + 1}/{len(docs)}")
    res = pd.DataFrame(rows)
    y = docs["label"].to_numpy()

    agg = pd.DataFrame({m: C.scores(y, res[m].to_numpy()) for m in
                        ["doc", "mean", "median", "max", "share_ai", "blend"]}).T[["roc_auc", "f1", "precision", "recall"]]
    conf = confidence_table(res, y)
    aucs, example = mixed_docs(df, args.mixed, doc_b, sent_b, seed=7)

    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    agg.round(4).to_csv(out / "aggregation_comparison.csv")
    conf.round(4).to_csv(out / "confidence_range_check.csv")
    pd.concat([docs[["id", "dataset", "label"]], res], axis=1).round(4).to_csv(out / "sentence_scores_sample.csv", index=False)
    fig_summary(agg, conf, sp_h, sp_a, args.figures)

    # example pages for the report / Phase 3 mock-up (open in a browser, screenshot)
    fig_dir = Path(args.figures)
    for label, name in [(1, "example_ai"), (0, "example_human")]:
        t = str(docs[(docs.label == label) & (docs.dataset == "daigt_v2")]["text"].iloc[0])
        (fig_dir / f"{name}.html").write_text(to_html(t, score_text(t, doc_b, sent_b)), encoding="utf-8")
    if example:
        (fig_dir / "example_mixed.html").write_text(
            to_html(example, score_text(example, doc_b, sent_b), title="Mixed text: human half + AI half"),
            encoding="utf-8")

    print("\n=== document score from sentence scores ===\n" + agg.round(4).to_string())
    print("\n=== confidence range check ===\n" + conf.round(4).to_string())
    if len(aucs):
        print(f"\n=== mixed human+AI documents (n={len(aucs)}) ===\n"
              f"within-document AUC of sentence scores: mean {aucs.mean():.3f}, median {np.median(aucs):.3f}, "
              f"share of documents > 0.5: {(aucs > 0.5).mean():.1%}")
        pd.DataFrame({"within_doc_auc": aucs}).to_csv(out / "mixed_text_localisation.csv", index=False)
    print(f"\nexamples: {fig_dir}/example_ai.html, example_human.html, example_mixed.html")


if __name__ == "__main__":
    main()
