import numpy as np
import pandas as pd
import torch
from sklearn.metrics import brier_score_loss, log_loss


def predict_logits(trainer, tokenized_split):
    return np.asarray(trainer.predict(tokenized_split).predictions)


def fit_temperature(logits, labels):
    logits_tensor = torch.tensor(logits, dtype=torch.float64)
    labels_tensor = torch.tensor(labels, dtype=torch.long)
    log_temperature = torch.nn.Parameter(torch.zeros((), dtype=torch.float64))
    criterion = torch.nn.CrossEntropyLoss()
    optimizer = torch.optim.LBFGS(
        [log_temperature],
        lr=0.1,
        max_iter=50,
        line_search_fn="strong_wolfe",
    )

    def closure():
        optimizer.zero_grad()
        temperature = log_temperature.exp()
        loss = criterion(logits_tensor / temperature, labels_tensor)
        loss.backward()
        return loss

    optimizer.step(closure)
    return float(log_temperature.exp().detach())


def probabilities_from_logits(logits, temperature=1.0):
    scaled_logits = np.asarray(logits, dtype=np.float64) / temperature
    scaled_logits -= scaled_logits.max(axis=1, keepdims=True)
    exponentiated = np.exp(scaled_logits)
    return exponentiated / exponentiated.sum(axis=1, keepdims=True)


def compare_calibration(validation_logits, y_validation, temperature):
    uncalibrated = probabilities_from_logits(validation_logits)[:, 1]
    calibrated = probabilities_from_logits(validation_logits, temperature)[:, 1]
    return pd.DataFrame(
        [
            {
                "model": "Uncalibrated",
                "Brier score": brier_score_loss(y_validation, uncalibrated),
                "Log loss": log_loss(y_validation, uncalibrated),
            },
            {
                "model": "Temperature-scaled",
                "Brier score": brier_score_loss(y_validation, calibrated),
                "Log loss": log_loss(y_validation, calibrated),
            },
        ]
    ).set_index("model")
