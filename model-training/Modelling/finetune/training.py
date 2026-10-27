import os
import numpy as np
import torch
from sklearn.metrics import accuracy_score, f1_score
from transformers import (
    AutoModelForSequenceClassification,
    EarlyStoppingCallback,
    Trainer,
    TrainingArguments,
    trainer_utils
)

ID2LABEL = {0: "HUMAN", 1: "AI"}
LABEL2ID = {"HUMAN": 0, "AI": 1}

def compute_metrics(eval_prediction):
    logits, labels = eval_prediction
    predictions = np.argmax(logits, axis=1)
    # F1 on the AI class, the same selection metric as the feature-based models
    return {"accuracy": accuracy_score(labels, predictions), "f1": f1_score(labels, predictions)}

def train(model, RANDOM_STATE, tokenized_dataset, tokenizer, data_collator, resume_checkpoint=False):
    model = AutoModelForSequenceClassification.from_pretrained(
        model,
        num_labels=2,
        id2label=ID2LABEL,
        label2id=LABEL2ID,
    )

    use_bf16 = torch.cuda.is_available() and torch.cuda.is_bf16_supported()

    training_args = TrainingArguments(
        output_dir="checkpoints",
        learning_rate=5e-5,
        per_device_train_batch_size=16,
        per_device_eval_batch_size=32,
        num_train_epochs=3, # 5
        weight_decay=0.01,
        warmup_steps=0.1,
        eval_strategy="epoch",
        save_strategy="epoch",
        logging_strategy="steps",
        logging_steps=100,
        load_best_model_at_end=True,
        metric_for_best_model="f1",
        greater_is_better=True,
        save_total_limit=2,
        bf16=use_bf16,
        fp16=torch.cuda.is_available() and not use_bf16,
        report_to="none",
        seed=RANDOM_STATE,
        data_seed=RANDOM_STATE,
    )

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=tokenized_dataset["train"],
        eval_dataset=tokenized_dataset["val"],
        processing_class=tokenizer,
        data_collator=data_collator,
        compute_metrics=compute_metrics,
        callbacks=[EarlyStoppingCallback(early_stopping_patience=1)],
    )
    
    checkpoint = None
    if resume_checkpoint and os.path.isdir(training_args.output_dir):
        checkpoint = trainer_utils.get_last_checkpoint(training_args.output_dir)
        
    print(f"Resuming from {checkpoint}" if checkpoint else "Starting training from scratch")
    
    trainer.train(resume_from_checkpoint=checkpoint)  # None = start fresh
    print(f"Best checkpoint: {trainer.state.best_model_checkpoint}")
    print(f"Best validation F1: {trainer.state.best_metric:.2%}")
    return trainer
    
