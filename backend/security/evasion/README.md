# 2.8 Advanced security: detection evasion

An attacker swaps letters for look-alike Unicode characters (a Cyrillic "а" for a Latin "a") or
hides invisible characters between letters. A reader sees the same text; the model sees different
characters and its style features change, so AI-written text can be judged "human".

We attack our own running API, measure how often it works, add a defence, and measure again with
the same texts, the same seeds and the same scripts. Only ever run this against your own app.

## Threat model (written by Rohan)

### Who attacks
A user who submits AI-generated text and wants it judged human. They only have public access to
`/api/v1/detect`, not to the model or the server.

### What they want
To make the model give a different verdict by using characters that look the same to a reader but
are processed differently.

### What they can do
Replace characters so the text looks unchanged to a human reader but uses different Unicode
characters, or replace words with synonyms. Every response returns a score, so the attacker can
see which change works and try again.

### Attacks tested

| Attack | Description |
| --- | --- |
| Cyrillic look-alikes | Cyrillic letters that look like Latin ones but are different characters |
| Greek look-alikes | Greek letters that look like Latin ones but are different characters |
| Armenian & Cherokee look-alikes | the same trick with alphabets the first defence did not cover, to test an attacker who adapts |
| Zero-width characters | invisible characters inserted between letters |
| Bidi controls | bidirectional control characters inserted between letters |
| Unusual spaces | normal spaces replaced with other Unicode space characters |
| Fullwidth characters | letters replaced by their fullwidth forms |
| Mixed | all of the character attacks together, each with a share of the rate |
| Paraphrase | known words swapped for synonyms |

Each character attack is run at 5, 10, 20 and 40% of characters.

### Attacks that do not apply

- **Access control**: the endpoint is a public, stateless scoring call with no accounts and no
  stored or personal data to reach.
- **SSRF**: submissions are processed locally; the server makes no outbound requests.
- **Command injection**: text goes straight to the model and never through a system command.
- **SQL injection**: there is no database; a submission is only scored.

## Files

| File | What it does |
|---|---|
| `attacks.py` | the attacks: Cyrillic and Greek look-alikes, zero-width, bidi controls, unusual spaces, fullwidth, mixed, paraphrase, and Armenian & Cherokee look-alikes (`unseen_lookalikes`, kept out of the first defence to test an attacker who adapts) |
| `detect_client.py` | sends one text to `POST /api/v1/detect`, retrying politely when the server is busy |
| `select_texts.py` | picks the fixed set: 500 AI test texts the app catches, 500 human test texts |
| `Data processing/select_samples.py` | Rohan's offline alternative: the same kind of selection using `Modelling/predict.py`, no server needed (`--scorer none` picks by dataset label only); it writes `model-training/data/selected.csv`, so pass `--selected ../model-training/data/selected.csv` to `run_attacks.py` (from `backend`) |
| `data/selected.csv` | that fixed set, committed so everyone measures the same texts |
| `run_attacks.py` | scores every text unchanged and attacked: AI texts at 4 strengths × 5 seeds, human texts once |
| `evaluate.py` | evasion rate per attack and strength, 95% bootstrap intervals, spread across seeds, share of characters actually changed, per-seed table, human false positives; `--count-uncertain` also counts "uncertain" as evasion |
| `compare.py` | before vs after chart and table |
| `baseline_check.py` | which attacks the app's existing cleaning already undoes (no server needed) |
| `costs.py` | what the defence costs: clean texts changed, extra time, false positives, multilingual warnings (`--only multilingual` reruns just that check) |
| `collect_multilingual.py` | fetches the 50 human-written Wikipedia leads (CC BY-SA 4.0) in `data/multilingual_human.csv`, so the multilingual check can be repeated |
| `no_defence.patch` | switches the defence off for the before run (apply, measure, then `git checkout` the two files) |
| `build_confusables.py` | shows where the look-alike table in `app/ml/confusables.py` came from |
| `data/multilingual_human.csv` | 50 genuine human texts from Wikipedia: 30 in other languages and scripts, 20 English leads (some quoting native-script names), with their source URLs |

**Evasion rate** = the share of AI texts the app caught that are judged "human" once attacked.
"Uncertain" is reported separately as partial evasion.

## Commands (PowerShell, from `backend`, server running with `uvicorn app.main:app --port 8000`)

The texts are already chosen (`data/selected.csv`). Rerun `select_texts.py` only if the model changes.

### Before the defence

The defence is already in `app/ml/clean.py`. To measure without it, switch it off for a while
(from the repo folder; never commit this):

```powershell
git apply --ignore-whitespace backend/security/evasion/no_defence.patch
```

Start the server, then from `backend`:

```powershell
python security/evasion/baseline_check.py
python security/evasion/run_attacks.py --label before       # about 25 min, 100,000 requests
python security/evasion/evaluate.py --label before
python security/evasion/compare.py
```

If it stops part way, run the same command with `--resume`. `--n-seeds 3` runs fewer seeds for a quicker check. Then stop the server and switch the
defence back on (from the repo folder):

```powershell
git checkout -- backend/app/ml/clean.py backend/app/ml/input_adapters.py
```

### After the defence

Restart the server so it loads the defended `app/ml/clean.py`, then:

```powershell
python security/evasion/run_attacks.py --label after
python security/evasion/evaluate.py --label after
python security/evasion/compare.py
python security/evasion/costs.py
```

## The defence (`app/ml/clean.py`)

Every request already passes through `normalise_text()` before the model. The defence adds three
steps there:

1. **Remove characters that draw nothing**: all format characters (zero-width, bidi controls) and
   the other default-ignorable characters.
2. **Any Unicode space becomes a normal space.**
3. **Look-alike letters become Latin**, using a table generated from the Unicode confusables data
   (`app/ml/confusables.py`), but only where they disguise English: inside a word that also has
   Latin letters, or a whole word of look-alikes in text that is otherwise Latin. Genuine Russian
   or Greek words use letters with no Latin twin, so they are left alone.

It counts the disguised characters it undid; from 3 upwards the response carries the warning
"N disguised characters ... were found and cleaned before scoring" in the existing `warnings` list,
so the API shape does not change.

Plain ASCII text skips steps 1 to 3 entirely, so normal input costs no extra time.

## Results

Headline numbers, the costs and the limitations are in the 2.8 section of `backend/README.md`.
Everything is seeded (text choice, attacks, the model), so rerunning on another machine gives the
same evasion rates; only the timings change.
