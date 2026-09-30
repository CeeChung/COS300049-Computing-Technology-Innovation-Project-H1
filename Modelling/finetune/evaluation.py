"""Final evaluation, confusion matrix plot and error inspection.

The positive class is AI-generated text. A false positive is human text
classified as AI; a false negative is AI text classified as human.
"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    confusion_matrix,
    log_loss,
)

from calibration import probabilities_from_logits

DECISION_THRESHOLD = 0.5


def evaluate_split(split_name, labels, logits, temperature):
    y_true = np.asarray(labels, dtype=np.int64)
    ai_probability = probabilities_from_logits(logits, temperature)[:, 1]
    y_pred = (ai_probability >= DECISION_THRESHOLD).astype(np.int64)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return {
        "split": split_name,
        "accuracy": accuracy_score(y_true, y_pred),
        "brier_score": brier_score_loss(y_true, ai_probability),
        "log_loss": log_loss(y_true, ai_probability),
        "true_negative": tn,
        "false_positive": fp,
        "false_negative": fn,
        "true_positive": tp,
    }


def evaluate_all(dataset, split_logits, temperature):
    return pd.DataFrame(
        [
            evaluate_split(name, dataset[name]["label"], split_logits[name], temperature)
            for name in ("train", "validation", "test")
        ]
    ).set_index("split")


def test_predictions(test_dataset, test_logits, temperature):
    y_test = np.asarray(test_dataset["label"], dtype=np.int64)
    ai_probability = probabilities_from_logits(test_logits, temperature)[:, 1]
    y_pred = (ai_probability >= DECISION_THRESHOLD).astype(np.int64)
    return y_test, y_pred, ai_probability


def plot_confusion_matrix(y_test, y_test_pred, path="distilbert-confmat.svg"):
    # AI is listed first so the matrix reads TP, FN, FP, TN.
    test_matrix = confusion_matrix(y_test, y_test_pred, labels=[1, 0])
    cell_labels = np.asarray(
        [
            ["True positive (TP)", "False negative (FN)"],
            ["False positive (FP)", "True negative (TN)"],
        ]
    )

    fig, ax = plt.subplots(figsize=(6, 6))
    ax.imshow(test_matrix, cmap="Blues", vmin=0, vmax=test_matrix.max())

    for row in range(2):
        for column in range(2):
            value = test_matrix[row, column]
            dark = value > test_matrix.max() / 2
            text_color = "white" if dark else "#222222"
            ax.text(
                column,
                row - 0.08,
                f"{value:,}",
                ha="center",
                va="center",
                color=text_color,
                fontsize=24,
            )
            ax.text(
                column,
                row + 0.14,
                cell_labels[row, column],
                ha="center",
                va="center",
                color=text_color,
                fontsize=10,
                fontweight="bold" if dark else "normal",
            )

    ax.set_xticks([0, 1], labels=["AI", "Human"])
    ax.set_yticks([0, 1], labels=["AI", "Human"])
    ax.set_xlabel("Model prediction", fontsize=13, fontweight="bold", labelpad=15)
    ax.set_ylabel("Actual label", fontsize=13, fontweight="bold", labelpad=15)
    ax.axhline(0.5, color="#d0d0d0", linewidth=1)
    ax.axvline(0.5, color="#d0d0d0", linewidth=1)
    ax.tick_params(axis="both", labelsize=11, pad=7)

    for spine in ax.spines.values():
        spine.set_color("#555555")
        spine.set_linewidth(1)

    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path


def confident_errors(test_dataset, y_test, y_test_pred, ai_probability, top_n=20):
    errors = pd.DataFrame(
        {
            "id": test_dataset["id"],
            "actual": np.where(y_test == 1, "AI", "Human"),
            "prediction": np.where(y_test_pred == 1, "AI", "Human"),
            "ai_probability": ai_probability,
            "source_collection": test_dataset["source_collection"],
            "generator_model": test_dataset["generator_model"],
            "text": [text[:300] for text in test_dataset["text"]],
        }
    )
    errors = errors[errors["actual"] != errors["prediction"]].copy()
    errors["prediction_confidence"] = np.where(
        errors["prediction"] == "AI",
        errors["ai_probability"],
        1.0 - errors["ai_probability"],
    )
    return errors.sort_values("prediction_confidence", ascending=False).head(top_n)
