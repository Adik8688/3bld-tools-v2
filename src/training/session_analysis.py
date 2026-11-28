
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]

INPUT_FILE = PROJECT_ROOT / "outputs" / "csvs" / "all_data.csv"
OUTPUT_FILE = PROJECT_ROOT / "outputs" / "session_stats.csv"


# --------------------------------------------------
# Data loading
# --------------------------------------------------

def load_all_data() -> pd.DataFrame:
    """Load enriched training data and calculate PR metrics."""

    df = pd.read_csv(INPUT_FILE, sep=";")

    df["session_date"] = pd.to_datetime(df["date"]).dt.date

    # Predicted / actual time ratios
    df["exec_pr"] = (
        df["predicted_exec_time"] / df["exec_sec"]
    )

    df["memo_pr"] = (
        df["predicted_memo_time"] / df["memo_sec"]
    )

    # Avoid division by zero and invalid values
    df[["exec_pr", "memo_pr"]] = (
        df[["exec_pr", "memo_pr"]]
        .replace([np.inf, -np.inf], np.nan)
    )

    return df


# --------------------------------------------------
# Session metrics
# --------------------------------------------------

def calculate_combined_pr(df_session: pd.DataFrame) -> float:
    """Calculate the mean combined PR of the best 50% of solves."""

    count = len(df_session)
    required = max(1, int(count * 0.5))

    solved = df_session[df_session["is_dnf"] == 0].copy()

    if len(solved) < required:
        return 0.0

    solved["combined_pr"] = (
        solved["memo_pr"] + solved["exec_pr"]
    ) / 2

    return solved.nlargest(
        required,
        "combined_pr",
    )["combined_pr"].mean()


def session_stats(df_session: pd.DataFrame) -> dict:
    """Calculate statistics for one training session."""

    count = len(df_session)

    if count == 0:
        return {
            "count": 0,
            "accuracy": 0.0,
            "mean": np.nan,
            "combined_pr": 0.0,
        }

    solved = df_session[df_session["is_dnf"] == 0]

    return {
        "count": count,
        "accuracy": len(solved) / count,
        "mean": solved["time_sec"].mean(),
        "combined_pr": calculate_combined_pr(df_session),
    }


# --------------------------------------------------
# Performance scaling
# --------------------------------------------------

def scale_combined_pr(df: pd.DataFrame) -> pd.DataFrame:
    """Scale combined PR scores to the 1-10 range.

    Baseline: 1.0 -> 5
    Best session: 10
    """

    df = df.copy()

    p_max = df["combined_pr"].max()

    if pd.isna(p_max) or p_max <= 1:
        df["combined_pr_scaled"] = 5.0
        return df

    scaled = 5 + 5 * (
        (df["combined_pr"] - 1) / (p_max - 1)
    )

    df["combined_pr_scaled"] = scaled.clip(1, 10)

    return df


# --------------------------------------------------
# Main analysis
# --------------------------------------------------

def analyze_sessions() -> None:
    """Generate session statistics from enriched training data."""

    df = load_all_data()

    rows = []

    for session_date, df_session in df.groupby("session_date"):
        stats = session_stats(df_session)
        stats["date"] = session_date
        rows.append(stats)

    columns = [
        "date",
        "mean",
        "count",
        "accuracy",
        "combined_pr",
    ]

    out_df = pd.DataFrame(rows)

    if out_df.empty:
        print("No training sessions found.")
        return

    out_df = scale_combined_pr(out_df)

    out_df = out_df[
        columns + ["combined_pr_scaled"]
    ].sort_values("date")

    # Round numeric columns
    numeric_columns = out_df.select_dtypes(
        include="number"
    ).columns

    out_df[numeric_columns] = (
        out_df[numeric_columns].round(2)
    )

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    out_df.to_csv(
        OUTPUT_FILE,
        sep=";",
        index=False,
    )

    print(f"Saved session stats to: {OUTPUT_FILE}")


if __name__ == "__main__":
    analyze_sessions()
