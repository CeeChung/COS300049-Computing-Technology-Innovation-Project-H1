# Data Processing

Turns the raw dataset(s) into one clean, deduplicated feature table plus within-AI
clustering results

# Activate venv then download the requirements
pip install -r requirements.txt
```

## Run from root
```
:: base only
python '.\Data processing\run_pipeline.py' --daigt ".\dataset\raw\drcat\train_v2_drcat_02.csv"

:: base + HC3 add-on
python '.\Data processing\run_pipeline.py' --daigt ".\dataset\raw\drcat\train_v2_drcat_02.csv" --hc3 ".\dataset\raw\HC3\all.jsonl"
```
Options: --no-near-dup, --min-tokens N, --cluster-k K, --use-lm.

## Stages / outputs (in data/)
1. schema   -> data/unified_raw.csv
2. clean    -> data/unified_clean.csv
3. features -> data/features.csv
4. cluster  -> data/cluster_composition.csv, data/cluster_descriptions.csv

Files: schema.py, clean.py, features.py, cluster.py, attacks.py, run_pipeline.py.
