# Security
## Security Threat Model
### Who attacks
A user that submits AI-generated text and wants it to be evaluated as human text, with a public access only to `/api/v1/detect` and not the model or server.

### What they want
Deceive the model into producing a different verdict by using different characters that visually look similar but are processed differently.

### What they can do
Replace texts in the submission so that they visually look similar to a human reader but are processed differently by a tokenizer as they use different unicode characters, or replace words with synonyms. Server responses give scoring feedback based on submissions, which the attacker can use to see which text modification attack is effective on the prediction.

## Attacks
| Attack | Description |
| --- | --- |
| Cyrillic look-alikes | Cyrillic characters visually similar to Latin counterparts, but different to a tokenizer |
| Greek look-alikes | Greek characters visually similar to Latin counterparts, but different to a tokenizer |
| Zero-Width Characters | Invisible characters inserted between characters |
| Bidi Controls | Bidirectional control characters |
| Unusual Spaces | Spaces replaced with other Unicode space characters |
| Full-Width Characters | Characters replaced by their full-width forms, which are different to a tokenizer |
| Mixed Attacks | A mixture of the 6 character attacks defined above, with each sharing a divided rate |

### Rates
Different character replacement rates are tested against the system for evasion rate before and after the defence is implemented:
5%, 10%, 20%, 40%.

### Inapplicable attacks
- **Access Control**: The endpoint is only a public and stateless scoring call without any other sensitive or personal data that the attacker can access.
- **SSRF**: Submissions are only processed locally, and the server does not make any requests other than submissions to the model for scoring.
- **Command injection**: Text is directly sent to the model for scoring, and is not sent through or processed by any commands
- **SQL Injection**: Similar to the reason for command injection, the submission does not go through any database queries and is only sent for scoring.

## Step 1: Select samples from the dataset to evaluate
```bash
python "Data processing/select_samples.py" --n 500 --csv data/unified_clean.csv
python "Data processing/select_samples.py" --n 500 --csv data/unified_clean.csv --scorer none # Selects text based on raw classification
```
- `n`: Number of AI and Human text samples to select for testing (default = 500)
- `--scorer`: Criteria of texts to select (default = predict)
  -  `--scorer predict` select texts that the model predicts as AI or Human
  -  `--scorer none` selects text based on raw classification in the dataset

Saves output to `data/unified_clean.csv`

## Step 2: Run attacks through `/api/v1/detect`
```bash
# In a separate terminal
cd backend
uvicorn app.main:app --reload
```

```bash
python backend/security/evasion/run_attacks.py --selected data/selected.csv --base-url http://localhost:8000 --n-seeds 5
```
- `--selected`: Output of the selected samples: 500 AI texts and 500 human texts by default
- `--n-seeds`: Number of seeds to test and average
- `--seed`: Value of first seed, and the following seeds are n+1

Saves output to `.../evasion/results/attack_results.csv`

## Step 3: Evaluate baseline evasion before defence is applied
```bash
python backend/security/evasion/analyse_baseline.py
```
Saves output to `.../evasion/results/baseline_...`
