# finetune.py - use DistilBERT for training on AI vs human text
# Clean data->Split->Tokenize->Configure Trainer->Train->Test Predictions
# Columns are retained in the prediction file so it can be joined with features.csv and cluster labels by id
# Run from root: python Modelling/finetune_distilbert.py 
#               --data data/unified_clean.csv --features data/features.csv 
#               --outdir distilbert-aitext

import argparse
import numpy as np
import pandas as pd
import torch
from datasets import Dataset
from sklearn.metrics import accuracy_score, precision_recall_fscore_support
from transformers import (
    AutoModelForSequenceClassification, AutoTokenizer, DataCollatorWithPadding,
    EarlyStoppingCallback, Trainer, TrainingArguments, set_seed
)

import inspect
from transformers import __version__ as t_version


def parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="unified_raw.csv")
    ap.add_argument("--features", default=None,
                    help="features.csv to pull 'split' (and 'label' as fallback) from, merged by id. "
                         "Needed when --data's own split column is missing/empty.")
    ap.add_argument("--outdir", default="distilbert-aitext")
    ap.add_argument("--model", default="distilbert-base-uncased")
    ap.add_argument("--max_len", type=int, default=256)
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--bs", type=int, default=16)
    return ap.parse_args()


def load_model(args):
    model = AutoModelForSequenceClassification.from_pretrained(
        args.model,
        num_labels = 2,
        id2label = {
            0: "human",
            1: "ai"
        },
        label2id = {
            "human": 0,
            "ai": 1
        }
    )
    return model


def load_data(args):
    df = pd.read_csv(args.data)
    split_missing = "split" not in df.columns or df["split"].isna().all()
    if split_missing:
        if not args.features:
            raise ValueError(
                "--data has no usable 'split' column (missing or all-NaN), and --features wasn't "
                "given to pull it from. Pass --features features.csv (must share the 'id' column)."
            )
        feat = pd.read_csv(args.features, usecols=lambda c: c in {"id", "split", "label"})
        if "id" not in df.columns or "id" not in feat.columns:
            raise ValueError("Both --data and --features need an 'id' column to merge split on.")
        merge_cols = ["id", "split"] + (["label"] if "label" not in df.columns else [])
        df = df.drop(columns=[c for c in ["split"] if c in df.columns]).merge(
            feat[merge_cols], on="id", how="left")
        n_unmatched = df["split"].isna().sum()
        if n_unmatched:
            print(f"WARNING: {n_unmatched} of {len(df)} rows had no matching id in --features "
                  "and will be dropped (no split assigned).")
            df = df.dropna(subset=["split"])

    df = df.dropna(subset=["text", "label"])
    df["label"] = df["label"].astype(int)
    print("split column value counts:", df["split"].value_counts(dropna=False).to_dict())
    train_df = df[df.split == "train"]
    val_df = df[df.split == "val"]
    test_df = df[df.split == "test"]
    print(f"train={len(train_df)} val={len(val_df)} test={len(test_df)}  AI share (train)={train_df.label.mean() if len(train_df) else float('nan'):.2f}")
    for name, part in [("train", train_df), ("val", val_df), ("test", test_df)]:
        if len(part) == 0:
            raise ValueError(
                f"'{name}' split is empty after filtering df.split == '{name}'. "
                f"Actual values found in the split column: {sorted(df['split'].dropna().unique().tolist())}. "
                f"Check for a naming mismatch (e.g. 'Train'/'validation' instead of 'train'/'val'), "
                f"stray whitespace, or that --data points at the right file."
            )
    return train_df, val_df, test_df


def build_datasets(args, tok, train_df, val_df, test_df):
    def to_dataset(df):
        ds = Dataset.from_pandas(df[["text", "label"]].reset_index(drop=True))
        return ds.map(
            lambda b: tok(b["text"], truncation=True, max_length=args.max_len),
            batched=True, remove_columns=["text"]
        )

    train_ds, val_ds, test_ds = to_dataset(train_df), to_dataset(val_df), to_dataset(test_df)
    return train_ds, val_ds, test_ds


def metrics(eval_pred):
    logits, labels = eval_pred
    preds = np.argmax(logits, axis=-1)
    prec, rec, f1, _ = precision_recall_fscore_support(labels, preds, average="binary", zero_division=0)
    return {"accuracy": accuracy_score(labels, preds), "precision": prec, "recall": rec, "f1": f1}


def build_training_args(args):
    # Build kwargs based on the supported arguments of the current transformers version
    desired = dict(
        output_dir = args.outdir,
        num_train_epochs = args.epochs,
        learning_rate = args.lr,
        per_device_train_batch_size = args.bs,
        per_device_eval_batch_size = args.bs * 2,
        weight_decay = 0.01,
        warmup_ratio = 0.1,
        eval_strategy = "epoch",
        evaluation_strategy = "epoch",    # fallback name if eval_strategy is not available
        save_strategy = "epoch",
        load_best_model_at_end = True,
        metric_for_best_model = "f1",
        save_total_limit = 2,
        fp16 = torch.cuda.is_available(),
        report_to = "none"
    )

    accepted = set(inspect.signature(TrainingArguments.__init__).parameters)
    dropped = [k for k in desired if k not in accepted]
    kwargs = {k: v for k, v in desired.items() if k in accepted}
    if dropped:
        print(f"NOTE: this transformers version doesn't support {dropped}; skipping them "
              f"(consider `pip install -U transformers` to get warmup_ratio / eval_strategy support).")
    if "eval_strategy" not in kwargs and "evaluation_strategy" not in kwargs:
        raise RuntimeError(
            "eval_strategy nor evaluation_strategy is not supported by the current transformers version"
            "Run `pip install -U transformers` and retry."
        )

    targs = TrainingArguments(**kwargs)
    return targs


def train_and_evaluate(model, targs, tok, train_ds, val_ds, test_ds):
    trainer = Trainer(
        model = model,
        args = targs,
        train_dataset = train_ds,
        eval_dataset = val_ds,
        data_collator = DataCollatorWithPadding(tok),
        compute_metrics = metrics,
        callbacks = [EarlyStoppingCallback(early_stopping_patience=1)],
    )
    
    trainer.train()

    # Evaluation
    out = trainer.predict(test_ds)
    print("Test metrics:", out.metrics)
    probs = torch.softmax(torch.tensor(out.predictions), dim=-1).numpy()
    return trainer, probs


def save_outputs(args, trainer, tok, test_df, probs):
    test_df = test_df.copy()
    test_df["pred"] = probs.argmax(axis=1)
    test_df["prob_ai"] = probs[:, 1]
    test_df.to_csv(f"{args.outdir}/test_predictions.csv", index=False)

    trainer.save_model(f"{args.outdir}/best")
    tok.save_pretrained(f"{args.outdir}/best")
    print(f"Saved predictions to {args.outdir}/test_predictions.csv")


def main():
    print(f"Transformers version: {t_version}")
    args = parse_args()
    set_seed(1)

    model = load_model(args)
    train_df, val_df, test_df = load_data(args)

    tok = AutoTokenizer.from_pretrained(args.model)
    train_ds, val_ds, test_ds = build_datasets(args, tok, train_df, val_df, test_df)

    targs = build_training_args(args)
    trainer, probs = train_and_evaluate(model, targs, tok, train_ds, val_ds, test_ds)
    save_outputs(args, trainer, tok, test_df, probs)


if __name__ == "__main__":
    main()
