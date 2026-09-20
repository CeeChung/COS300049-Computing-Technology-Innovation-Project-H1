
import os
import pandas as pd
import kagglehub

DATASET_HANDLE = "thedrcat/daigt-v2-train-dataset"
CSV_FILENAME = "train_v2_drcat_02.csv"  # training file


def load_daigt_v2() -> pd.DataFrame:
    # Downloads (or reuses a cached copy) and returns the local folder path
    dataset_dir = kagglehub.dataset_download(DATASET_HANDLE)
    print(f"Dataset downloaded to: {dataset_dir}")

    available_files = os.listdir(dataset_dir)
    print("Files in dataset folder:", available_files)

    csv_path = os.path.join(dataset_dir, CSV_FILENAME)
    if not os.path.exists(csv_path):
        raise FileNotFoundError(
            f"Expected '{CSV_FILENAME}' but it wasn't in {dataset_dir}. "
            f"Files found: {available_files}. Update CSV_FILENAME to match."
        )

    df = pd.read_csv(csv_path)
    return df


if __name__ == "__main__":
    df = load_daigt_v2()
    print(f"\nLoaded {len(df)} rows, {len(df.columns)} columns")
    print("Columns:", list(df.columns))
    print("\nLabel distribution:")
    print(df["label"].value_counts())
    print("\nFirst few rows:")
    print(df.head())