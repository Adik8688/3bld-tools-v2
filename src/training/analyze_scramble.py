
#!/usr/bin/env python3

import sys
from pathlib import Path
import argparse

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.training.scramble_analysis import analyze_scramble


def main():
    parser = argparse.ArgumentParser(
        description="Process a scramble and display cube analysis."
    )

    parser.add_argument(
        "scramble",
        help="Scramble string to analyze (wrap in quotes)",
    )

    args = parser.parse_args()

    pipeline = analyze_scramble(args.scramble)

    print(f"Scramble: {args.scramble}")
    pipeline.scrambled_cube.print_cube()

    print("\nReconstruction (before optimization):")
    pipeline.solver.print_solution(pipeline.solution)

    print("\nBasic properties:")
    for key, value in pipeline.basic_props.items():
        print(f"{key}: {value}")

    print("\nExtra properties:")
    for key, value in pipeline.detailed_props.items():
        print(f"{key}: {value}")

    print("\nDetailed reconstruction:")
    for key, value in pipeline.detailed_reco.items():
        if "Alg" in value:
            print(f"{key} // {value['Alg']} ({value['Mean']}s)")
        else:
            print(key)


if __name__ == "__main__":
    main()
