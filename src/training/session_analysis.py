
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

def most_common_dnf(df_session: pd.DataFrame):
    """Return the most frequent DNF reason (ties: first alphabetically)."""

    reasons = df_session.loc[
        df_session["is_dnf"] == 1, "dnf_reason"
    ].dropna()

    if reasons.empty:
        return None

    return reasons.mode().iloc[0]


def calculate_prs(df_session: pd.DataFrame) -> dict:
    """Calculate mean PRs and scores of the best 50% of solves by combined PR."""

    count = len(df_session)
    required = max(1, int(count * 0.5))
    columns = ["exec_pr", "memo_pr", "combined_pr"]
    scores = ["memo_score", "exec_score"]

    solved = df_session[df_session["is_dnf"] == 0].copy()

    if len(solved) < required:
        return {**dict.fromkeys(columns, 0.0), **dict.fromkeys(scores, np.nan)}

    solved["combined_pr"] = (
        solved["memo_pr"] + solved["exec_pr"]
    ) / 2

    best = solved.nlargest(required, "combined_pr")

    # Scores are averaged over the same best half (solves without a score skipped)
    return {
        **best[columns].mean().to_dict(),
        **best[scores].astype("Float64").mean().to_dict(),
    }


def session_stats(df_session: pd.DataFrame) -> dict:
    """Calculate statistics for one training session."""

    count = len(df_session)

    if count == 0:
        return {
            "count": 0,
            "accuracy": 0.0,
            "mean": np.nan,
            "exec_pr": 0.0,
            "memo_pr": 0.0,
            "combined_pr": 0.0,
            "memo_score": np.nan,
            "exec_score": np.nan,
            "most_common_dnf": None,
        }

    solved = df_session[df_session["is_dnf"] == 0]

    return {
        "count": count,
        "accuracy": len(solved) / count,
        "mean": solved["time_sec"].mean(),
        **calculate_prs(df_session),
        "most_common_dnf": most_common_dnf(df_session),
    }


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
        "exec_pr",
        "memo_pr",
        "combined_pr",
        "memo_score",
        "exec_score",
        "most_common_dnf",
    ]

    out_df = pd.DataFrame(rows)

    if out_df.empty:
        print("No training sessions found.")
        return

    out_df = out_df[columns].sort_values("date")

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
