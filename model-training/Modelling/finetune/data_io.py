import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from datasets import Dataset, DatasetDict

def load_data(cleaned_data_pth, feature_pth):
    # Merge features and unified_clean
    cleaned_data = pd.read_csv(cleaned_data_pth)
    feature = pd.read_csv(feature_pth)

    common_cols = list(set(cleaned_data.columns).intersection(set(feature.columns)))
    merged = pd.merge(cleaned_data, feature, on=common_cols, how="inner")
    
    dataset = DatasetDict(
        {
            split_name: Dataset.from_pandas(
                group.reset_index(drop=True), preserve_index=False
            )
            for split_name, group in merged.groupby("split")
        }
    )
    print("Dataset loaded:\n", dataset)
    
    split_summary = pd.DataFrame(
        [
            {
                "split": split_name,
                "human": split_dataset["label"].count(0),
                "ai": split_dataset["label"].count(1),
                "total": len(split_dataset),
            }
            for split_name, split_dataset in dataset.items()
        ]
    ).set_index("split")

    print(split_summary)
    
    return dataset

def export_model(params, trainer, tokenizer, temperature, outdir, max_length=256):
    from platform import python_version
    from importlib.metadata import version
    from evaluation import DECISION_THRESHOLD
    
    MODEL_NAME, RANDOM_STATE = params
    
    ARTIFACT_DIR = Path(outdir)
    METADATA_PATH = ARTIFACT_DIR / "detector-config.json"
    
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

    trainer.save_model(ARTIFACT_DIR)
    tokenizer.save_pretrained(ARTIFACT_DIR)

    metadata = {
        "base_model": MODEL_NAME,
        "label_mapping": {"human": 0, "ai": 1},
        "max_length": max_length,
        "decision_threshold": DECISION_THRESHOLD,
        "calibration": "temperature scaling",
        "temperature": temperature,
        "best_validation_f1": float(trainer.state.best_metric),
        "best_checkpoint": trainer.state.best_model_checkpoint,
        "random_state": RANDOM_STATE,
        "python_version": python_version(),
        "package_versions": {
            package: version(package)
            for package in [
                "datasets",
                "numpy",
                "scikit-learn",
                "torch",
                "transformers",
            ]
        },
    }

    METADATA_PATH.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    print(f"Saved model and tokenizer to {ARTIFACT_DIR}")
    print(f"Saved detector configuration to {METADATA_PATH}")
    return ARTIFACT_DIR