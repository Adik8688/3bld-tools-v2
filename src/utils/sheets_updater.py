import gspread
from google.oauth2.service_account import Credentials
from pathlib import Path
import pandas as pd

SPREADSHEET_ID = "1JSbJndyccBsDMC3I9l29ZUW1Mlws8PX-aW3jGPl4D_M"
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
        Updates a specific sheet in the Google Spreadsheet with DataFrame content.

        Args:
            df (pd.DataFrame): DataFrame containing the data to upload.
            sheet_name (str): The target sheet name within the spreadsheet.
        """

        df = df.map(lambda x: x.strftime('%Y-%m-%d') if isinstance(x, pd.Timestamp) else x)

        # Open the sheet
        sheet = self.client.open_by_key(self.spreadsheet_id).worksheet(sheet_name)

        # Convert DataFrame to list format for Google Sheets
        data = df.values.tolist()  # Ensure all data is string-compatible

        # Determine the range to update
        num_rows, num_cols = df.shape
        col_letter = chr(64 + num_cols)  # Convert column number to letter (e.g., 3 -> C)
        update_range = f"A2:{col_letter}{num_rows + 1}"

        # Update only the necessary range
        sheet.update(update_range, data)

        print(f"Updated {sheet_name} successfully!")
