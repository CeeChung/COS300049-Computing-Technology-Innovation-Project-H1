#python Modelling/finetune/finetune.py --checkpoint True --ds data --outdir artifacts/distilbert-ai-detector
from argparse import ArgumentParser
from pathlib import Path

import numpy as np
import torch

from data_io import load_data, export_model
import tokenize_ds
import training
import calibration
import evaluation

from transformers import AutoTokenizer, set_seed

MODEL_NAME = "distilbert/distilbert-base-uncased"
MAX_LENGTH = 256 # 512
RANDOM_STATE = 10

def main():
    set_seed(RANDOM_STATE)
    if torch.cuda.is_available():
        device = torch.device("cuda")
    elif torch.backends.mps.is_available():
        device = torch.device("mps")
    else:
        device = torch.device("cpu")

    print("Device:", device)
    
    ap = ArgumentParser()
    ap.add_argument("--ds", help="directory that contains the dataset and features")
    ap.add_argument("--data", help="name of data file", default="unified_clean.csv")
    ap.add_argument("--features", help="name of features file", default="features.csv")
    ap.add_argument("--checkpoint", help="use last saved checkpoint", default=False)
    ap.add_argument("--outdir", default=Path("artifacts") / "distilbert-ai-detector")
    ap = ap.parse_args()

    cleaned_data_pth = str(Path(ap.ds) / ap.data)
    feature_pth = str(Path(ap.ds) / ap.features)
    
    print("Dataset Path:", cleaned_data_pth)
    print("Features Path:", feature_pth)
    print("[1/5] data: forming dataset from data and features file")
    dataset = load_data(cleaned_data_pth, feature_pth)

    print("[2/5] tokenize: tokenizing dataset")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    tokenized, data_collator = tokenize_ds.tokenize_dataset(dataset, tokenizer)

    print("[3/5] training: training and finetuning")
    trainer = training.train(MODEL_NAME, RANDOM_STATE, tokenized, tokenizer, data_collator, bool(ap.checkpoint))
 
    print("[4/5] calibration: scaling temperature on val split")
    split_logits = {
        name: calibration.predict_logits(trainer, tokenized[name])
        for name in ("train", "val", "test")
    }
    y_validation = np.asarray(dataset["val"]["label"], dtype=np.int64)
    temperature = calibration.fit_temperature(split_logits["val"], y_validation)
    print(f"Learned temperature: {temperature:.4f}")
    print(
        calibration.compare_calibration(
            split_logits["val"], y_validation, temperature
        ).round(4)
    )
    
    params = MODEL_NAME, RANDOM_STATE
    
    export_model(params, trainer, tokenizer, temperature, ap.outdir)

    print("[5/5] evaluation")
    print(evaluation.evaluate_all(dataset, split_logits, temperature))
    y_test, y_test_pred, test_probability = evaluation.test_predictions(
        dataset["test"], split_logits["test"], temperature
    )
    path = evaluation.plot_confusion_matrix(y_test, y_test_pred)
    print(f"Saved confusion matrix to {path}")
    print(
        evaluation.confident_errors(
            dataset["test"], y_test, y_test_pred, test_probability
        )
    )

if __name__ == "__main__":
    main()
