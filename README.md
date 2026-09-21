# COS300049-Computing-Technology-Innovation-Project-H1
Session 23 Group 4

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

Use **either** venv or conda — both install the same dependencies.

### Option A — venv (Windows)

```bat
python -m venv venv
venv\Scripts\activate
pip install -r "Data processing/requirements.txt"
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
conda create -n ai4cyber python=3.11 -y
conda activate ai4cyber
pip install -r "Data processing/requirements.txt"
python -m nltk.downloader cmudict
```

`python -m nltk.downloader cmudict` is a one-time step so `textstat` can compute
the readability features.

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
