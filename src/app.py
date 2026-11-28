from src.training.preprocessing import process_all_csvs
from src.training.session_analysis import analyze_sessions
from src.training.upload import upload_outputs


def main():
    process_all_csvs()
    analyze_sessions()
    upload_outputs()


if __name__ == "__main__":
    main()