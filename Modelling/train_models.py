# train_models.py - P2: tune, compare and save every classifier on the frozen split.
# Models: taught baselines (LogReg, SVM, KNN, Decision Tree, Random Forest) + beyond-unit boosters
# (XGBoost, LightGBM). Hyper-parameters are picked on VAL only; TEST is touched once per model.
#
# run from the repo root:  python Modelling/train_models.py
# faster first try:        python Modelling/train_models.py --skip-cv --models logreg random_forest lightgbm

from __future__ import annotations

import argparse
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.calibration import CalibratedClassifierCV
from sklearn.neighbors import KNeighborsClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.inspection import permutation_importance
from sklearn.metrics import roc_curve

import common as C

SEED = 42
# LightGBM >=4.6 renamed eval_set; keep the old name so older installs still work
warnings.filterwarnings("ignore", message=".*eval_set.*is deprecated.*")


# ---------- model zoo: factory + small grid (kept small on purpose: 82k rows x 7 models) ----------

def _xgb(**p):
    from xgboost import XGBClassifier
    base = dict(n_estimators=2000, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8,
                tree_method="hist", eval_metric="logloss", n_jobs=-1, random_state=SEED)
    base.update(p)
    return XGBClassifier(**base)


def _lgbm(**p):
    from lightgbm import LGBMClassifier
    base = dict(n_estimators=2000, learning_rate=0.05, subsample=0.8, subsample_freq=1,
                colsample_bytree=0.8, class_weight="balanced", n_jobs=-1,
                random_state=SEED, verbose=-1)
    base.update(p)
    return LGBMClassifier(**base)


ZOO = {
    # scale-sensitive models get a StandardScaler inside the pipeline -> fitted on train only (no leakage)
    "logreg": (lambda **p: make_pipeline(StandardScaler(), LogisticRegression(
        max_iter=3000, class_weight="balanced", **p)),
        [{"C": 0.1}, {"C": 1.0}, {"C": 10.0}]),
    "linear_svm": (lambda **p: make_pipeline(StandardScaler(), CalibratedClassifierCV(
        LinearSVC(class_weight="balanced", **p), cv=3)),
        [{"C": 0.1}, {"C": 1.0}]),
    # distance-based: without scaling, Yule's K (~100s) would swamp ratios (~0.01)
    "knn": (lambda **p: make_pipeline(StandardScaler(), KNeighborsClassifier(
        weights="distance", n_jobs=-1, **p)),
        [{"n_neighbors": 5}, {"n_neighbors": 15}, {"n_neighbors": 31}]),
    # depth / leaf size = pruning, the lecture's fix for single-tree overfitting
    "decision_tree": (lambda **p: DecisionTreeClassifier(class_weight="balanced", random_state=SEED, **p),
        [{"max_depth": 6, "min_samples_leaf": 20}, {"max_depth": 10, "min_samples_leaf": 20},
         {"max_depth": 16, "min_samples_leaf": 10}]),
    "random_forest": (lambda **p: RandomForestClassifier(
        n_estimators=300, class_weight="balanced", n_jobs=-1, random_state=SEED, **p),
        [{"min_samples_leaf": 1}, {"min_samples_leaf": 3, "max_features": 0.5}]),
    # boosting: trees are added one at a time to fix the previous trees' errors
    "xgboost": (_xgb, [{"max_depth": 4}, {"max_depth": 6}, {"max_depth": 8}]),
    "lightgbm": (_lgbm, [{"num_leaves": 31}, {"num_leaves": 63}, {"num_leaves": 127}]),
}
BOOSTERS = {"xgboost", "lightgbm"}


def fit(name, params, Xtr, ytr, Xval=None, yval=None):
    make, _ = ZOO[name]
    params = dict(params)
    if name == "xgboost":
        params.setdefault("scale_pos_weight", float((ytr == 0).sum() / max((ytr == 1).sum(), 1)))
    if name in BOOSTERS and Xval is not None and "n_estimators" not in params:
        # early stopping on VAL: stop adding trees once val loss stops improving
        if name == "xgboost":
            m = make(early_stopping_rounds=50, **params)
            m.fit(Xtr, ytr, eval_set=[(Xval, yval)], verbose=False)
            params["n_estimators"] = int(m.best_iteration) + 1
        else:
            import lightgbm as lgb
            m = make(**params)
            m.fit(Xtr, ytr, eval_set=[(Xval, yval)], callbacks=[lgb.early_stopping(50, verbose=False)])
            params["n_estimators"] = int(m.best_iteration_ or m.n_estimators)
        return m, params
    m = make(**params).fit(Xtr, ytr)
    return m, params


def proba(m, X):
    return m.predict_proba(X)[:, 1]


def tune(name, Xtr, ytr, Xval, yval):
    # grid search on the fixed VAL split (one fit per setting instead of k per setting)
    best = None
    for params in ZOO[name][1]:
        t0 = time.time()
        m, fixed = fit(name, params, Xtr, ytr, Xval, yval)
        f1 = C.scores(yval, proba(m, Xval))["f1"]
        print(f"    {name:14s} {str(fixed):55s} val F1={f1:.4f} ({time.time() - t0:.0f}s)")
        if best is None or f1 > best[0]:
            best = (f1, m, fixed, time.time() - t0)
    return best


def bootstrap_f1_ci(y, pred, B=1000, seed=SEED):
    # resample the test set to show how much F1 would move on a different sample of texts
    rng = np.random.default_rng(seed)
    n, out = len(y), np.empty(B)
    for b in range(B):
        i = rng.integers(0, n, n)
        yt, yp = y[i], pred[i]
        tp = np.sum((yt == 1) & (yp == 1))
        out[b] = 2 * tp / max(np.sum(yt == 1) + np.sum(yp == 1), 1)
    return np.percentile(out, [2.5, 97.5])


def mcnemar_p(y, pred_a, pred_b):
    # paired test on the SAME test rows: do the two models make significantly different mistakes?
    a_ok, b_ok = pred_a == y, pred_b == y
    b, c = int(np.sum(a_ok & ~b_ok)), int(np.sum(~a_ok & b_ok))
    return 1.0 if b + c == 0 else binomtest(min(b, c), b + c, 0.5).pvalue


def cv_f1(name, params, X, y, folds, sample, seed=SEED):
    # k-fold CV on train: is the gap between models bigger than fold-to-fold noise?
    if sample and len(y) > sample:
        idx = np.random.default_rng(seed).choice(len(y), sample, replace=False)
        X, y = X[idx], y[idx]
    p = dict(params)
    if name == "xgboost":
        p.setdefault("scale_pos_weight", float((y == 0).sum() / max((y == 1).sum(), 1)))
    est = ZOO[name][0](**p)
    s = cross_val_score(est, X, y, cv=StratifiedKFold(folds, shuffle=True, random_state=seed),
                        scoring="f1", n_jobs=1)
    return s.mean(), s.std()


def cross_dataset(name, params, df, cols):
    # domain shift: learn only from DAIGT essays, test on HC3 Q&A answers
    tr, te = df[df["dataset"] == "daigt_v2"], df[df["dataset"] != "daigt_v2"]
    if tr.empty or te.empty:
        return {}
    m, _ = fit(name, params, C.to_matrix(tr, cols), tr["label"].to_numpy())
    r = C.scores(te["label"].to_numpy(), proba(m, C.to_matrix(te, cols)))
    return {"xd_f1": r["f1"], "xd_recall": r["recall"], "xd_roc_auc": r["roc_auc"]}


# ---------- figures ----------

def fig_comparison(res, out):
    plt = C.plot_setup()
    r = res.sort_values("test_f1")
    y = np.arange(len(r))
    fig, ax = plt.subplots(figsize=(6.4, 0.42 * len(r) + 1.2))
    ax.errorbar(r["test_f1"], y, xerr=[r["test_f1"] - r["f1_ci_low"], r["f1_ci_high"] - r["test_f1"]],
                fmt="o", color=C.INK, ms=6, capsize=3, label="Random split (test, 95% CI)", zorder=3)
    if "xd_f1" in r:
        ax.hlines(y, r["xd_f1"], r["test_f1"], color=C.GRID, lw=2, zorder=1)
        ax.scatter(r["xd_f1"], y, color=C.AI, s=36, zorder=3, label="Cross-dataset (train DAIGT, test HC3)")
    ax.set_yticks(y, r.index)
    ax.set_xlabel("F1 on AI class")
    ax.set_title("Model comparison: in-distribution vs unseen domain")
    ax.legend(loc="lower right", fontsize=8)
    C.save_fig(fig, out, "fig_model_comparison")


def fig_overfit(res, out):
    plt = C.plot_setup()
    r = res.sort_values("test_f1")
    y = np.arange(len(r))
    fig, ax = plt.subplots(figsize=(6.4, 0.42 * len(r) + 1.2))
    ax.barh(y - 0.2, r["train_f1"], 0.4, color=C.GRID, label="Train")
    ax.barh(y + 0.2, r["test_f1"], 0.4, color=C.HUMAN, label="Test")
    for i, (a, b) in enumerate(zip(r["train_f1"], r["test_f1"])):
        ax.text(max(a, b) + 0.005, i, f"gap {a - b:+.3f}", va="center", fontsize=7, color=C.INK2)
    ax.set_yticks(y, r.index)
    ax.set_xlim(min(0.5, r["test_f1"].min() - 0.05), 1.08)
    ax.set_xlabel("F1 on AI class")
    ax.set_title("Train vs test F1 (large gap = overfitting)")
    ax.legend(loc="lower right", fontsize=8)
    C.save_fig(fig, out, "fig_train_test_gap")


def fig_roc(yte, probs, out):
    plt = C.plot_setup()
    fig, ax = plt.subplots(figsize=(4.4, 4.2))
    order = sorted(probs, key=lambda k: -C.scores(yte, probs[k])["roc_auc"])
    for i, k in enumerate(order):
        fpr, tpr, _ = roc_curve(yte, probs[k])
        ax.plot(fpr, tpr, lw=1.4, color=C.CATEGORICAL[i % len(C.CATEGORICAL)],
                label=f"{k} (AUC {C.scores(yte, probs[k])['roc_auc']:.3f})")
    ax.plot([0, 1], [0, 1], ls="--", color=C.INK2, lw=0.8)
    ax.set_xlabel("False positive rate (human flagged as AI)")
    ax.set_ylabel("True positive rate (AI caught)")
    ax.set_title("ROC curves on the test split")
    ax.legend(fontsize=7, loc="lower right")
    C.save_fig(fig, out, "fig_roc_curves")


def fig_importance(model, name, Xval, yval, cols, train_df, out, csv_dir, n=5000):
    # permutation importance: shuffle one feature, measure the AUC drop -> model-agnostic and,
    # unlike tree 'gain', not biased towards continuous features with many split points
    rng = np.random.default_rng(SEED)
    idx = rng.choice(len(yval), min(n, len(yval)), replace=False)
    pi = permutation_importance(model, Xval[idx], yval[idx], scoring="roc_auc",
                                n_repeats=5, random_state=SEED, n_jobs=1)
    # direction comes from the data, not the model: which class has the higher mean
    ai_mean = train_df[train_df.label == 1][cols].mean()
    hu_mean = train_df[train_df.label == 0][cols].mean()
    imp = (pd.DataFrame({"feature": cols, "drop_auc": pi.importances_mean, "std": pi.importances_std,
                         "higher_in": np.where(ai_mean > hu_mean, "AI", "Human")})
           .sort_values("drop_auc"))
    imp.to_csv(Path(csv_dir) / "feature_importance.csv", index=False)

    plt = C.plot_setup()
    fig, ax = plt.subplots(figsize=(6.2, 0.28 * len(imp) + 1.2))
    colors = [C.AI if h == "AI" else C.HUMAN for h in imp["higher_in"]]
    ax.barh([C.NICE.get(f, f) for f in imp["feature"]], imp["drop_auc"], xerr=imp["std"],
            color=colors, error_kw={"lw": 0.8, "ecolor": C.INK2})
    ax.set_xlabel("Drop in validation ROC-AUC when the feature is shuffled")
    ax.set_title(f"What the final model ({name}) relies on")
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=C.AI, label="higher in AI text"),
                       Patch(color=C.HUMAN, label="higher in human text")], loc="lower right", fontsize=8)
    C.save_fig(fig, out, "fig_feature_importance")
    return imp


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser(description="Tune, compare and save all classifiers.")
    ap.add_argument("--features", default="data/features.csv")
    ap.add_argument("--models", nargs="+", default=list(ZOO), choices=list(ZOO))
    ap.add_argument("--out", default="models")
    ap.add_argument("--figures", default="figures")
    ap.add_argument("--cv", type=int, default=5, help="k for k-fold CV on train")
    ap.add_argument("--cv-sample", type=int, default=30000, help="train rows used for CV (0 = all)")
    ap.add_argument("--skip-cv", action="store_true")
    ap.add_argument("--skip-cross", action="store_true", help="skip the train-DAIGT/test-HC3 check")
    args = ap.parse_args()

    df, parts, cols = C.load_splits(args.features)
    Xtr, ytr = C.to_matrix(parts["train"], cols), parts["train"]["label"].to_numpy()
    Xva, yva = C.to_matrix(parts["val"], cols), parts["val"]["label"].to_numpy()
    Xte, yte = C.to_matrix(parts["test"], cols), parts["test"]["label"].to_numpy()
    # fixed train subsample for the train-F1 (overfitting) check; scoring all 82k rows adds nothing
    sub = np.random.default_rng(SEED).choice(len(ytr), min(20000, len(ytr)), replace=False)
    print(f"features={len(cols)}  train={len(ytr):,}  val={len(yva):,}  test={len(yte):,}")

    rows, fitted, probs = [], {}, {}
    for name in args.models:
        print(f"\n[{name}]")
        val_f1, m, params, fit_s = tune(name, Xtr, ytr, Xva, yva)
        t0 = time.time()
        p = proba(m, Xte)
        pred_ms = 1000 * (time.time() - t0) / len(yte) * 1000
        te = C.scores(yte, p)
        lo, hi = bootstrap_f1_ci(yte, (p >= 0.5).astype(int))
        row = {"model": name, "params": str(params), "val_f1": val_f1,
               "train_f1": C.scores(ytr[sub], proba(m, Xtr[sub]))["f1"],
               **{f"test_{k}": v for k, v in te.items()},
               "f1_ci_low": lo, "f1_ci_high": hi,
               "fit_seconds": round(fit_s, 1), "predict_ms_per_1k": round(pred_ms, 2)}
        if not args.skip_cv:
            row["cv_f1_mean"], row["cv_f1_std"] = cv_f1(name, params, Xtr, ytr, args.cv, args.cv_sample)
        if not args.skip_cross:
            row.update(cross_dataset(name, params, df, cols))
        print("    " + "  ".join(f"{k}={v:.4f}" for k, v in row.items() if isinstance(v, float)))
        rows.append(row)
        fitted[name], probs[name] = (m, params), p

    res = pd.DataFrame(rows).set_index("model")
    # final model = best on VALIDATION, so the test set never influences the choice
    best = res["val_f1"].idxmax()
    best_pred = (probs[best] >= 0.5).astype(int)
    res["mcnemar_p_vs_final"] = [mcnemar_p(yte, best_pred, (probs[k] >= 0.5).astype(int))
                                 for k in res.index]

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    res.round(4).to_csv(out / "model_comparison.csv")
    # every model's test probabilities, so error analysis can compare models on the same rows
    pd.DataFrame({"id": parts["test"]["id"], "label": yte, **probs}).to_csv(
        out / "test_predictions.csv", index=False)

    m, params = fitted[best]
    C.save_bundle(out / "final_model.joblib", model=m, name=best, params=params,
                  feature_cols=cols, threshold=0.5,
                  test_metrics=res.loc[best, [c for c in res.columns if c.startswith("test_")]].to_dict())
    # the linear baseline is small, so keep it too (useful as a fast fallback in Phase 3)
    if "logreg" in fitted and best != "logreg":
        C.save_bundle(out / "baseline_logreg.joblib", model=fitted["logreg"][0], name="logreg",
                      params=fitted["logreg"][1], feature_cols=cols, threshold=0.5)

    print("\n=== model comparison (sorted by test F1) ===")
    show = [c for c in ["val_f1", "train_f1", "test_f1", "f1_ci_low", "f1_ci_high", "test_roc_auc",
                        "cv_f1_mean", "cv_f1_std", "xd_f1", "xd_roc_auc", "mcnemar_p_vs_final",
                        "fit_seconds"] if c in res]
    print(res[show].sort_values("test_f1", ascending=False).round(4).to_string())
    print(f"\nfinal model (best validation F1): {best} {params}")

    fig_comparison(res, args.figures)
    fig_overfit(res, args.figures)
    fig_roc(yte, probs, args.figures)
    imp = fig_importance(m, best, Xva, yva, cols, parts["train"], args.figures, out)
    print("\n=== permutation importance (top 8) ===")
    print(imp.sort_values("drop_auc", ascending=False).head(8).round(4).to_string(index=False))
    print(f"\nsaved: {out}/model_comparison.csv, test_predictions.csv, final_model.joblib")


if __name__ == "__main__":
    main()
