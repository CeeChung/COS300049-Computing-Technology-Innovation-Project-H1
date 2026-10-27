# python Modelling/finetune/inference.py "text one" "text two" --artifact artifacts/distilbert-ai-detector
import argparse
import json
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer


if torch.cuda.is_available():
    device = torch.device("cuda")
elif torch.backends.mps.is_available():
    device = torch.device("mps")
else:
    device = torch.device("cpu")


def load_detector(artifact_dir, metadata_path):
    artifact_dir = Path(artifact_dir)
    metadata_path = Path(metadata_path)
    if not metadata_path.is_absolute() and not metadata_path.exists():
        metadata_path = artifact_dir / metadata_path       # default: <artifact>/detector-config.json
    
    tokenizer = AutoTokenizer.from_pretrained(artifact_dir)
    model = AutoModelForSequenceClassification.from_pretrained(artifact_dir)
    config = json.loads(metadata_path.read_text(encoding="utf-8"))
    
    
    model.to(device)
    model.eval()
    return tokenizer, model, config, device


def predict_ai_probability(texts, tokenizer, model, config, device):
    """Return the calibrated probability that each text is AI-generated."""
    inputs = tokenizer(
        texts,
        padding=True,
        truncation=True,
        max_length=config["max_length"],
        return_tensors="pt",
    ).to(device)
    with torch.inference_mode():
        logits = model(**inputs).logits
        calibrated_logits = logits / config["temperature"]
        return calibrated_logits.softmax(dim=1)[:, 1].cpu().numpy()


def classify(texts, detector):
    tokenizer, model, config, device = detector
    probabilities = predict_ai_probability(texts, tokenizer, model, config, device)
    for text, probability in zip(texts, probabilities):
        label = "AI" if probability >= config["decision_threshold"] else "Human"
        print(f"{label}: {probability:.1%} AI probability | {text}")
    return probabilities


def main():
    parser = argparse.ArgumentParser(description="Classify text as human or AI.")
    parser.add_argument("texts", nargs="+", help="one or more texts to classify")
    parser.add_argument("--artifact", help="model and tokenizer folder", default=Path("artifacts") / "distilbert-ai-detector")
    parser.add_argument("--metadata", help="name of detector config file", default="detector-config.json")
    ap = parser.parse_args()
 
    detector = load_detector(ap.artifact, ap.metadata)
    classify(ap.texts, detector)
 
 
if __name__ == "__main__":
    main()