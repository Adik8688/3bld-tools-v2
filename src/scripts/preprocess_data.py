from pathlib import Path
import pandas as pd
from .analyze_scramble import analyze_scramble_props
import hashlib
import pickle
import numpy as np



with open("models/memo_model.pkl", "rb") as f:
    memo_model = pickle.load(f)


def predict_memo(twists, flips, parity, corners, edges, buffers):
    X = np.array([[twists, flips, parity, corners, edges, buffers]])
    return float(memo_model.predict(X)[0])


# -----------------------------
# Hashing
# -----------------------------
def make_hash(scramble: str, date: str) -> str:
    s = (scramble + date).encode("utf-8")
    return hashlib.md5(s).hexdigest()


def load_existing(out_file):
    if out_file.exists():
        df = pd.read_csv(out_file, sep=";")
        return set(df["entry_hash"].tolist())
    return set()


# -----------------------------
# Main processing
# -----------------------------
def process_all_csvs():
    root = Path(__file__).resolve().parents[1]
    csv_dir = root / "csvs"
    out_dir = root / "outputs" / "csvs"
    out_dir.mkdir(parents=True, exist_ok=True)

    out_file = out_dir / "all_data.csv"

    # Load existing hashes
    existing_hashes = load_existing(out_file)

    new_rows = []

    for csv_file in csv_dir.glob("*.csv"):
        df = pd.read_csv(
            csv_file,
            sep=";",
            usecols=["Time", "Scramble", "Date", "P.1", "P.2"]
        )

        df.rename(columns={
            "Scramble": "scramble",
            "Date": "date",
            "P.1": "memo_sec",
            "P.2": "exec_sec"
        }, inplace=True)

        # DNF logic
        df["is_dnf"] = df["Time"].str.startswith("DNF").astype(int)
        df["time_sec"] = df.apply(
            lambda row: 0 if row["is_dnf"] else float(row["Time"]),
            axis=1
        )
        df = df.drop(columns=["Time"])

        # Hash for deduplication
        df["entry_hash"] = df.apply(
            lambda row: make_hash(row["scramble"], row["date"]),
            axis=1
        )

        # Only new rows
        df_new = df[~df["entry_hash"].isin(existing_hashes)]
        if df_new.empty:
            continue

        # Cube properties
        props = df_new["scramble"].apply(analyze_scramble_props)
        props_df = pd.DataFrame(list(props))
        df_new = pd.concat([df_new, props_df], axis=1)

        # -----------------------------
        # Extra metrics
        # -----------------------------
        # exec_diff
        df_new["exec_diff"] = df_new["exec_sec"] - df_new["predicted_exec_time"]
        
        X = df_new[["twists", "flips", "parity", "corners", "edges", "buffers"]].values
        df_new["predicted_memo_time"] = memo_model.predict(X)

        df_new["memo_diff"] = df_new["memo_sec"] - df_new["predicted_memo_time"]


        # Avoid division by zero for DNF
        df_new.loc[df_new["time_sec"] == 0, "performance_rate"] = None
        
        

        new_rows.append(df_new)

    if not new_rows:
        print("No new entries.")
        return

    new_data = pd.concat(new_rows, ignore_index=True)

    # Append or create file
    if out_file.exists():
        new_data.to_csv(out_file, sep=";", index=False, mode="a", header=False)
    else:
        new_data.to_csv(out_file, sep=";", index=False)

    print("Added rows:", len(new_data))
    print("Saved to:", out_file)
