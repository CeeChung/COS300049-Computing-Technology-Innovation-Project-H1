# Modelling

Required classification baselines for AI-vs-human detection.

## Run (from the repository root)

```
python Modelling/baseline_models.py --features "data/features.csv"
```

Trains Logistic Regression, Linear SVM and Random Forest on the `train` split of
the feature table and evaluates on the `test` split. Metrics are printed and
saved to `models/baseline_metrics.csv`.

Feature columns are auto-detected (everything except id/label/generator/domain/
dataset/n_tokens/split), so it stays in sync with the feature table.
