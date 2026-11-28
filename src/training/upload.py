from pathlib import Path

import pandas as pd

from src.utils.sheets_updater import GoogleSheetsUpdater


PROJECT_ROOT = Path(__file__).resolve().parents[1]

SHEETS = {
    "All_solves": PROJECT_ROOT / "outputs" / "csvs" / "all_data.csv",
    "Sessions": PROJECT_ROOT / "outputs" / "session_stats.csv",
}


def upload_outputs() -> None:
    """Upload all solves and session stats to Google Sheets."""

    updater = GoogleSheetsUpdater()

    for sheet_name, csv_file in SHEETS.items():
        updater.update_sheet(pd.read_csv(csv_file, sep=";"), sheet_name)


if __name__ == "__main__":
    upload_outputs()
