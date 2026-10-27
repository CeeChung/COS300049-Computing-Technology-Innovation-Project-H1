# Model training (Assignment 2)

Session 23 Group 4. This folder builds the model the web app serves. The web app itself is in
`../backend` and `../frontend`; see the README at the repository root.

**Run every command below from inside this folder** (`cd model-training`). The trained files the
back end loads are copied into `../backend/models/` and checked by SHA-256 when the server starts.

AI-Generated Content Detection — detecting whether a passage was written by a
human or a large language model.

## Getting the data

The raw datasets are **not** stored in this repository (they are large and are
kept out of Git). Download them once and place them in the folders below, then
run the pipeline to regenerate everything else.

Expected layout:

```
dataset/
  raw/
    drcat/
      train_v2_drcat_02.csv     <- base dataset (DAIGT-v2)
    HC3/
      all.jsonl                 <- additional dataset (HC3)
```

### 1. Base dataset — DAIGT-v2 (required)

- Source: https://www.kaggle.com/datasets/thedrcat/daigt-v2-train-dataset
- Download `train_v2_drcat_02.csv` and put it in `dataset/raw/drcat/`.
- (Downloading from Kaggle needs a free Kaggle account.)

### 2. Additional dataset — HC3 (for the heterogeneous-source integration)

- Source: https://huggingface.co/datasets/Hello-SimpleAI/HC3
- Under **Files and versions**, download `all.jsonl` and put it in
  `dataset/raw/HC3/`. (No account needed.)

## Environment setup

Use **either** venv or conda — both install the same dependencies. Use **Python 3.12**;
every package version is pinned in `requirements.txt` so all machines run the same code paths.

### Option A — venv (Windows)

```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python -m nltk.downloader cmudict
```

(On macOS/Linux the activate step is `source venv/bin/activate`.)

### Option B — conda

Simplest (uses environment.yml):
```bash
conda env create -f environment.yml
conda activate ai4cyber
python -m nltk.downloader cmudict
```

Or step by step:
```bash
conda create -n ai4cyber python=3.12 -y
conda activate ai4cyber
pip install -r requirements.txt
python -m nltk.downloader cmudict
```

`python -m nltk.downloader cmudict` is a one-time step so `textstat` can compute
the readability features.

## Run everything with one command

After setting up the environment and downloading the data, this runs every step below in
the right order (each step reads what the previous one wrote) and stops at the first error:

```bash
python run_all.py                 # about 1-1.5 hours on a laptop
python run_all.py --list          # show the 12 steps
python run_all.py --from-step 7   # resume from a step after fixing an error
```

The sections below run the same steps one at a time.

## Run the data-processing pipeline

Run from the repository root so the outputs land in the top-level `data/` folder:

```bash
python "Data processing/run_pipeline.py" \
    --daigt "dataset/raw/drcat/train_v2_drcat_02.csv" \
    --hc3 "dataset/raw/HC3/all.jsonl"
```

Outputs are written to `data/` (unified + cleaned CSVs, feature table, and the
clustering results). These are regenerated from the raw data, so they are not
committed to Git. Always run from the same folder so there is only one `data/`.

## Evaluation and analysis figures

Run from the repository root after the pipeline has produced `data/`:

```bash
# generalisation tests (random / cross-dataset / leave-one-generator-out) + heatmap
python "Data processing/evaluate_splits.py" --features "data/features.csv" --heatmap "figures/cross_generator_heatmap.png"

# adversarial hard set and robustness (character + paraphrase attacks)
python "Data processing/build_hard_set.py" --clean "data/unified_clean.csv" --features "data/features.csv"

# data-analysis figures used in the report (add --no-silhouette to skip the slow k scan)
python "Data processing/figures.py" --features "data/features.csv" --out figures
```

Figures are written to `figures/`; result tables (`split_results.csv`, `effect_sizes.csv`, ...) are
regenerated on every run.

```bash
# data-quality review: describe() per class, missing values, IQR outliers + box plots
python "Data processing/data_quality.py"

# clustering evaluation from the lectures: elbow, silhouette, Davies-Bouldin,
# V-measure against model family, a DBSCAN comparison (k-distance graph),
# and typical example texts per cluster (data/cluster_examples.md)
python "Data processing/cluster_eval.py"
```

## Train, evaluate and predict

Run from the repository root after the pipeline (each step reads the outputs of the one before):

```bash
python Modelling/train_models.py          # 7 classifiers, tuned on val; saves models/final_model.joblib
python Modelling/feature_ablation.py      # with vs without the over-used-phrase features
python Modelling/error_analysis.py        # confusion matrix, where it fails, FP/FN hand-inspection sheet
python Modelling/sentence_model.py        # sentence-window scorer (models/sentence_model.joblib)
python Modelling/sentence_experiment.py   # sentence -> document score, confidence range, mixed texts
python Modelling/input_experiment.py      # same texts as markdown / HTML / Word / PDF / screenshot
python Modelling/collected_test.py --folder data/tests_collect   # hand-collected chatbot + human test texts
```

For `collected_test.py`, name each file `<ai|human>__<source>__<anything>.<ext>`, for example
`ai__gemini__essay.md` or `human__reddit2019__01.txt`; any supported input type works.

Score new text. Any of these input types works; every one goes through the same input layer
(`Data processing/input_adapters.py`) before the model sees it:

```bash
python Modelling/predict.py --text "Paste a paragraph here."        # chatbot markdown / HTML is detected
python Modelling/predict.py --file essay.docx --html figures/essay_scored.html
python Modelling/predict.py --file answer.pdf
python Modelling/predict.py --file screenshot.png                   # OCR, see note below
python Modelling/predict.py --csv new_texts.csv --out predictions.csv
```

Screenshots and scanned PDFs need OCR. Best quality: install Tesseract
(Windows installer: https://github.com/UB-Mannheim/tesseract/wiki, default path is detected
automatically). Without it the code falls back to `rapidocr-onnxruntime` (pip only), which
works offline but can drop spaces in English text.

### Optional: DistilBERT (needs a GPU for the full data)

Run after `run_all.py` (it reads `data/` and `models/test_predictions.csv`). One command runs
every DistilBERT step in order and appends all output to `models/finetune_run_log.txt`:

```bash
pip install torch==2.14.0 transformers==5.17.0 datasets==5.0.1 accelerate==1.15.0
python Modelling/finetune/run_finetune.py                 # check -> train -> compare -> demo
python Modelling/finetune/run_finetune.py --list          # show the 4 steps
python Modelling/finetune/run_finetune.py --checkpoint    # resume training after a crash
python Modelling/finetune/run_finetune.py --from-step 3   # model already trained (e.g. on Colab)
```

Outputs: `artifacts/distilbert-ai-detector/` (model, tokenizer, `detector-config.json`,
`test_predictions.csv`, confusion matrix) and `models/distilbert_vs_features.csv`
(DistilBERT vs the feature model on the same test rows, with a McNemar test).

Single steps, if needed:

```bash
python Modelling/finetune/finetune.py --ds data --outdir artifacts/distilbert-ai-detector
python Modelling/finetune/compare.py --bert artifacts/distilbert-ai-detector/test_predictions.csv
python Modelling/finetune/inference.py "text to check" --artifact artifacts/distilbert-ai-detector
```

## Final model files

`models/final_model.joblib` (document model + feature list + threshold),
`models/sentence_model.joblib` (sentence scorer) and `data/phrase_lexicon.json` (the phrase lists
the features need) are all `predict.py` uses. The DistilBERT weights are optional.
