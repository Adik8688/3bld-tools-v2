
import hashlib
from pathlib import Path

import pandas as pd

from src.training.scramble_analysis import analyze_scramble_props
from src.training.predictions import load_memo_model, predict_memo_batch
from src.training.comment_metrics import add_comment_metrics


PROJECT_ROOT = Path(__file__).resolve().parents[1]

CSV_DIR = PROJECT_ROOT / "input_data" / "csvs"
OUTPUT_DIR = PROJECT_ROOT / "outputs" / "csvs"
OUTPUT_FILE = OUTPUT_DIR / "all_data.csv"

INPUT_COLUMNS = ["Time", "Comment", "Scramble", "Date", "P.1", "P.2"]


# --------------------------------------------------
# CSV loading and cleaning
# --------------------------------------------------

def load_csv(csv_file: Path) -> pd.DataFrame:
    """Load a raw training CSV."""

    return pd.read_csv(
        csv_file,
        sep=";",
        usecols=INPUT_COLUMNS,
    )


def preprocess_raw_data(df: pd.DataFrame) -> pd.DataFrame:
    """Clean raw training data and calculate entry hashes."""

    df = df.rename(columns={
        "Comment": "comment",
        "Scramble": "scramble",
        "Date": "date",
        "P.1": "memo_sec",
        "P.2": "exec_sec",
    }).copy()

    # Convert recorded times
    df["Time"] = df["Time"].astype("string")

    df["is_dnf"] = (
        df["Time"].str.startswith("DNF", na=False).astype(int)
    )

    df["time_sec"] = pd.to_numeric(
        df.loc[df["is_dnf"] == 0, "Time"],
        errors="raise",
    )

    df.loc[df["is_dnf"] == 1, "time_sec"] = 0

    df = df.drop(columns=["Time"])

    # Ensure numerical columns have numerical types
    for column in ["memo_sec", "exec_sec"]:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    # Generate hashes
    df["entry_hash"] = df.apply(
        lambda row: make_hash(row["scramble"], row["date"]),
        axis=1,
    )

    return df


# --------------------------------------------------
# Deduplication
# --------------------------------------------------

def make_hash(scramble: str, date: str) -> str:
    """Generate a stable identifier for a training entry.

    Keep this algorithm unchanged to remain compatible
    with existing all_data.csv entries.
    """

    value = (str(scramble) + str(date)).encode("utf-8")
    return hashlib.md5(value).hexdigest()


def load_existing_hashes(out_file: Path) -> set:
    """Load hashes of already processed entries."""

    if not out_file.exists():
        return set()

    df = pd.read_csv(
        out_file,
        sep=";",
        usecols=["entry_hash"],
    )

    return set(df["entry_hash"].dropna())


def remove_existing_entries(
    df: pd.DataFrame,
    existing_hashes: set,
) -> pd.DataFrame:
    """Remove previously processed entries and duplicates."""

    df = df[~df["entry_hash"].isin(existing_hashes)]

    # Also handle duplicates within the current input CSV
    df = df.drop_duplicates(subset=["entry_hash"], keep="first")

    return df.copy()


# --------------------------------------------------
# Cube analysis
# --------------------------------------------------

def enrich_with_cube_properties(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate cube properties for every new scramble."""

    props = df["scramble"].apply(analyze_scramble_props)

    props_df = pd.DataFrame(
        props.tolist(),
        index=df.index,
    )

    return pd.concat([df, props_df], axis=1)


# --------------------------------------------------
# Predictions and metrics
# --------------------------------------------------

def enrich_with_predictions(
    df: pd.DataFrame,
    model,
) -> pd.DataFrame:
    """Calculate predicted times and performance differences."""

    df = df.copy()

    df["predicted_memo_time"] = predict_memo_batch(model, df)

    df["exec_diff"] = (
        df["exec_sec"] - df["predicted_exec_time"]
    )

    df["memo_diff"] = (
        df["memo_sec"] - df["predicted_memo_time"]
    )

    return df


# --------------------------------------------------
# Output
# --------------------------------------------------

def refresh_comment_columns(out_file: Path, csv_files: list) -> None:
    """Re-parse the comments of existing entries.

    This applies changes to the DNF terms and definitions to old entries.
    In a dataset created before comments were stored, the comments are
    first filled in from the input CSVs.
    """

    if not out_file.exists():
        return

    # Read as text so that other values are written back unchanged
    old = pd.read_csv(out_file, sep=";", dtype=str, keep_default_na=False)
    df = old.copy()

    if "comment" not in df.columns:
        comments = {}

        for csv_file in csv_files:
            raw = preprocess_raw_data(load_csv(csv_file))
            comments.update(zip(raw["entry_hash"], raw["comment"].fillna("")))

        df["comment"] = df["entry_hash"].map(comments)

    df = add_comment_metrics(df, warn=False)
    df = df.astype("string").fillna("")

    if df.columns.equals(old.columns) and (df == old).all().all():
        return

    df.to_csv(out_file, sep=";", index=False)

    print(f"Updated comment columns in: {out_file}")


def append_data(df: pd.DataFrame, out_file: Path) -> None:
    """Append processed entries to the historical dataset."""

    if df.empty:
        return

    if out_file.exists():
        existing_columns = pd.read_csv(
            out_file,
            sep=";",
            nrows=0,
        ).columns.tolist()

        if existing_columns != df.columns.tolist():
            raise ValueError(
                "Output CSV schema mismatch.\n"
                f"Existing: {existing_columns}\n"
                f"New:      {df.columns.tolist()}"
            )

    df.to_csv(
        out_file,
        sep=";",
        index=False,
        mode="a" if out_file.exists() else "w",
        header=not out_file.exists(),
    )


# --------------------------------------------------
# Main processing
# --------------------------------------------------

def process_all_csvs() -> None:
    """Process all new training entries and append them."""

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    existing_hashes = load_existing_hashes(OUTPUT_FILE)
    csv_files = sorted(CSV_DIR.glob("*.csv"))

    refresh_comment_columns(OUTPUT_FILE, csv_files)

    if not csv_files:
        print("No input CSV files found.")
        return

    model = load_memo_model()

    total_added = 0

    for csv_file in csv_files:
        print(f"\nProcessing: {csv_file.name}")

        df = load_csv(csv_file)
        df = preprocess_raw_data(df)

        df_new = remove_existing_entries(df, existing_hashes)

        if df_new.empty:
            print("No new entries.")
            continue

        print(f"New entries: {len(df_new)}")

        # Expensive operations only for new entries
        df_new = enrich_with_cube_properties(df_new)
        df_new = enrich_with_predictions(df_new, model)
        df_new = add_comment_metrics(df_new)

        # Persist before moving to the next input file
        append_data(df_new, OUTPUT_FILE)

        # Update hashes only after successfully appending
        existing_hashes.update(df_new["entry_hash"])

        total_added += len(df_new)

    print(f"\nAdded rows: {total_added}")
    print(f"Saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    process_all_csvs()
