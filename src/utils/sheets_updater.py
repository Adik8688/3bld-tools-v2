import gspread
from google.oauth2.service_account import Credentials
from pathlib import Path
import pandas as pd

SPREADSHEET_ID = "1bilyF29jmzRcIdai3eDh_DnUaGUtywb4JFs7iW55-K8"
SERVICE_ACCOUNT_FILE = script_dir = Path(__file__).resolve().parent / 'creds.json'

class GoogleSheetsUpdater:
    def __init__(self, spreadsheet_id = SPREADSHEET_ID, service_account_file = SERVICE_ACCOUNT_FILE):
        """
        Initializes the Google Sheets Updater.

        Args:
            spreadsheet_id (str): The ID of the Google Spreadsheet.
            service_account_file (str): Path to the service account JSON key file.
        """
        self.spreadsheet_id = spreadsheet_id
        self.service_account_file = service_account_file
        self.client = self.authenticate()

    def authenticate(self):
        """Authenticates with Google Sheets API using service account credentials."""
        scopes = ["https://www.googleapis.com/auth/spreadsheets"]
        creds = Credentials.from_service_account_file(self.service_account_file, scopes=scopes)
        return gspread.authorize(creds)

    def update_sheet(self, df, sheet_name):
        """
        Replaces the content of a sheet with a header row and the DataFrame rows.
        The sheet is created if it does not exist.

        Args:
            df (pd.DataFrame): DataFrame containing the data to upload.
            sheet_name (str): The target sheet name within the spreadsheet.
        """

        df = df.map(lambda x: x.strftime('%Y-%m-%d') if isinstance(x, pd.Timestamp) else x)

        # Missing values are not valid JSON, so send them as empty cells
        df = df.astype(object).where(df.notna(), "")
        data = [df.columns.tolist()] + df.values.tolist()
        num_rows, num_cols = len(data), len(df.columns)

        spreadsheet = self.client.open_by_key(self.spreadsheet_id)

        try:
            sheet = spreadsheet.worksheet(sheet_name)
        except gspread.WorksheetNotFound:
            sheet = spreadsheet.add_worksheet(sheet_name, rows=num_rows, cols=num_cols)

        # Grow the grid if needed; writing outside it is an error
        if sheet.row_count < num_rows or sheet.col_count < num_cols:
            sheet.resize(
                rows=max(sheet.row_count, num_rows),
                cols=max(sheet.col_count, num_cols),
            )

        # Remove old values (formatting is kept) so no stale rows remain
        sheet.clear()
        sheet.update(data, "A1")

        print(f"Updated {sheet_name} successfully!")
