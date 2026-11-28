from pathlib import Path
import pandas as pd


def load_all_data():
    root = Path(__file__).resolve().parents[1]
    in_file = root / "outputs" / "csvs" / "all_data.csv"
    df = pd.read_csv(in_file, sep=";")

    # extract date only (no time)
    df["session_date"] = pd.to_datetime(df["date"]).dt.date

    # PRs from predicted vs actual
    df["exec_pr"] = df["predicted_exec_time"] / df["exec_sec"]
    df["memo_pr"] = df["predicted_memo_time"] / df["memo_sec"]

    # avoid division by zero
    df.loc[df["exec_sec"] == 0, "exec_pr"] = None
    df.loc[df["memo_sec"] == 0, "memo_pr"] = None

    return df

def session_stats(df_session: pd.DataFrame) -> dict:
    count = len(df_session)

    solved = df_session[df_session["is_dnf"] == 0].copy()

    accuracy = len(solved) / count
    mean_time = solved["time_sec"].mean()

    required = max(1, int(count * 0.5))

    # not enough successful solves
    if len(solved) < required:
        combined_pr = 0.0
    else:
        solved["combined_pr"] = (
            solved["memo_pr"] + solved["exec_pr"]
        ) / 2

        combined_pr = (
            solved.nlargest(required, "combined_pr")["combined_pr"]
            .mean()
        )

    return {
        "count": count,
        "accuracy": accuracy,
        "mean": mean_time,
        "combined_pr": combined_pr,
    }


def analyze_sessions():
    df = load_all_data()

    rows = []
    for session_date, df_session in df.groupby("session_date"):
        stats = session_stats(df_session)
        stats["date"] = session_date
        rows.append(stats)

    out_df = pd.DataFrame(rows).sort_values("date")

    # --- scale combined_pr: 1.0 -> 5, best -> 10, clip to [1, 10] ---
    p_max = out_df["combined_pr"].max()

    # avoid division by zero if somehow all combined_pr == 1
    if p_max == 1:
        out_df["combined_pr_scaled"] = 5.0
    else:
        scaled = 5 + 5 * (out_df["combined_pr"] - 1) / (p_max - 1)
        scaled = scaled.clip(lower=1, upper=10)
        out_df["combined_pr_scaled"] = scaled

    out_df = out_df[
        [
            "date",
            "mean",
            "count",
            "accuracy",
            "combined_pr",
            "combined_pr_scaled",
        ]
    ]
    # round numeric columns to 2 decimals
    for col in out_df.columns:
        if pd.api.types.is_numeric_dtype(out_df[col]):
            out_df[col] = out_df[col].round(2)

    root = Path(__file__).resolve().parents[1]
    out_file = root / "outputs" / "session_stats.csv"
    out_df.to_csv(out_file, sep=";", index=False)
    print("Saved session stats to:", out_file)


if __name__ == "__main__":
    analyze_sessions()
