# 2.8 Advanced security: detection evasion

An attacker swaps letters for look-alike Unicode characters (a Cyrillic "а" for a Latin "a") or
hides invisible characters between letters. A reader sees the same text; the model sees different
characters and its style features change, so AI-written text can be judged "human".

We attack our own running API, measure how often it works, add a defence, and measure again with
the same texts, the same seeds and the same scripts. Only ever run this against your own app.

## Files

| File | What it does |
|---|---|
| `attacks.py` | the attacks: Cyrillic and Greek look-alikes, zero-width, bidi controls, unusual spaces, fullwidth, mixed, paraphrase, and Armenian & Cherokee look-alikes (`unseen_lookalikes`, kept out of the first defence to test an attacker who adapts) |
| `detect_client.py` | sends one text to `POST /api/v1/detect`, retrying politely when the server is busy |
| `select_texts.py` | picks the fixed set: 500 AI test texts the app catches, 500 human test texts |
| `data/selected.csv` | that fixed set, committed so everyone measures the same texts |
| `run_attacks.py` | scores every text unchanged and attacked: AI texts at 4 strengths × 5 seeds, human texts once |
| `evaluate.py` | evasion rate per attack and strength, 95% bootstrap intervals, human false positives |
| `compare.py` | before vs after chart and table |
| `baseline_check.py` | which attacks the app's existing cleaning already undoes (no server needed) |
| `costs.py` | what the defence costs: clean texts changed, extra time, false positives, multilingual warnings |
| `no_defence.patch` | switches the defence off for the before run (apply, measure, then `git checkout` the two files) |
| `build_confusables.py` | shows where the look-alike table in `app/ml/confusables.py` came from |
| `data/multilingual_human.csv` | genuine non-English human texts written or collected by the team, for the warning-rate cost |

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

If it stops part way, run the same command with `--resume`. Then stop the server and switch the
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
