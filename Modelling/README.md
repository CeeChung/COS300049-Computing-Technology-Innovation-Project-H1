# Modelling and evaluation

Everything here reads the outputs of the data pipeline (`data/features.csv`,
`data/unified_clean.csv`) and uses the same frozen train / val / test split.
Run every command **from the repository root**.

```bash
pip install -r Modelling/requirements.txt
```

## Run order

| Step | Command | Owner | Time* |
|---|---|---|---|
| 1. Tune, compare and save all classifiers | `python Modelling/train_models.py` | P2 | 15-30 min |
| 2. Error analysis of the final model | `python Modelling/error_analysis.py` | P3 | < 1 min |
| 3. Train the sentence-window scorer | `python Modelling/sentence_model.py` | P3 | ~1-3 min |
| 4. Sentence aggregation + confidence experiment | `python Modelling/sentence_experiment.py` | P3 | ~1-3 min |
| 5. With vs without phrase features | `python Modelling/feature_ablation.py` | P2 | ~3 min |
| 6. Input-type experiment | `python Modelling/input_experiment.py` | P1 / P3 | ~5 min (OCR part slowest) |
| 7. Score new text (any input type) | `python Modelling/predict.py --file essay.docx` | all | seconds |
| 8. (optional) DistilBERT | `python Modelling/finetune/finetune.py --ds data` then `finetune/compare.py` | P3 | GPU |

\* on a 2-core laptop; faster with more cores. Quick first try of step 1:
`python Modelling/train_models.py --skip-cv --models logreg random_forest lightgbm`

## What each script does

- **`train_models.py`**: 7 models: Logistic Regression, Linear SVM, KNN, Decision Tree,
  Random Forest (taught) + XGBoost, LightGBM (beyond the unit). Each model's settings are
  picked with a small grid on the **validation** split. The final model is also chosen on
  validation, so the test split is only used for the final numbers. The script reports test
  metrics with a bootstrap 95% CI for F1, the train-vs-test gap (overfitting), 5-fold CV on
  train (fold-to-fold stability), cross-dataset F1 (train DAIGT, test HC3) and a McNemar
  test against the final model.
  Outputs: `models/model_comparison.csv`, `models/test_predictions.csv`,
  `models/final_model.joblib`, `models/feature_importance.csv`, and figures
  `fig_model_comparison`, `fig_train_test_gap`, `fig_roc_curves`, `fig_feature_importance`.
- **`error_analysis.py`**: confusion matrix; error rates by source, generator family and
  length; a feature profile of false positives vs true negatives and false negatives vs
  true positives; and `models/error_cases.md`, a hand-inspection sheet of the 10 most
  confident false positives and 10 most confident false negatives, each with its text, the
  features that made it look like the other class, and how many other models also got it
  wrong. Fill in the *Notes* lines by hand for the report.
- **`sentence_model.py`**: trains a scorer on 3-sentence windows. The document model can't
  score a single sentence because length-dependent features such as type-token ratio are
  out of range on short text.
- **`scoring.py`** (library): sentence scores, a document score and a 95% range
  (bootstrap over sentences), a verdict (likely AI / likely human / uncertain) and a
  colour-coded HTML page.
- **`sentence_experiment.py`**: compares ways to combine sentence scores into one document
  score, checks whether the confidence range means anything (accuracy when the range
  excludes 0.5 vs when it spans 0.5), and tests mixed human + AI texts. It also writes
  example pages `figures/example_*.html`.
- **`feature_ablation.py`**: same split and models with 18 vs 20 features (the two over-used-phrase
  rates from `Data processing/phrases.py`). The cross-dataset column refits the phrase lists on
  DAIGT only so HC3 never leaks into that test.
- **`input_experiment.py`**: the same test texts delivered as plain text, raw chatbot markdown,
  markdown / HTML / Word / PDF / screenshot through the input layer; reports AI recall, human false
  positive rate and how often the verdict matches the plain-text verdict.
- **`predict.py`**: command-line scoring of pasted text, any supported file, or a CSV:

```bash
python Modelling/predict.py --text "Paste a paragraph here."
python Modelling/predict.py --file essay.docx --html figures/essay_scored.html
python Modelling/predict.py --file screenshot.png
python Modelling/predict.py --csv new_texts.csv --out predictions.csv
```

## Final model files (for the submission zip)

`models/final_model.joblib` (document model + feature list + threshold) and
`models/sentence_model.joblib` (sentence scorer), plus `data/phrase_lexicon.json` (the phrase
lists the features need). The DistilBERT weights are optional and are not needed by `predict.py`.
