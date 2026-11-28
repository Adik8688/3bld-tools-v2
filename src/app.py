from src.training.preprocessing import process_all_csvs
from src.training.session_analysis import analyze_sessions


def main():
    process_all_csvs()
    analyze_sessions()


if __name__ == "__main__":
    main()