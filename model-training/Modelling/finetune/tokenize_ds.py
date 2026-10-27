import torch
from transformers import DataCollatorWithPadding

def tokenize_dataset(dataset, tokenizer, max_length=256):
    def tokenize_batch(batch):
        return tokenizer(
            batch["text"],
            truncation=True,
            max_length=max_length,
        )

    columns_to_remove = [
        column for column in dataset["train"].column_names if column != "label"
    ]

    tokenized = dataset.map(
        tokenize_batch,
        batched=True,
        remove_columns=columns_to_remove,
        desc="Tokenizing",
    )

    data_collator = DataCollatorWithPadding(
        tokenizer=tokenizer,
        pad_to_multiple_of=8 if torch.cuda.is_available() else None,
    )
    return tokenized, data_collator
