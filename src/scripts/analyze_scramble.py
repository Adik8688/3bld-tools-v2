#!/usr/bin/env python3
import sys
from pathlib import Path
import argparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.cube_utils.Pipeline import CubePipeline


def analyze_scramble_props(scramble: str) -> dict:
    pipeline = CubePipeline(scramble).run()

    base = pipeline.basic_props
    extra = pipeline.detailed_props
    
    return {
        # basic_props
        "twists": base.get("twists"),
        "flips": base.get("flips"),
        "parity": base.get("parity"),
        "corners": base.get("corners"),
        "edges": base.get("edges"),
        "total_algs": base.get("total_algs"),
        "difficulty": base.get("difficulty"),
        "buffers": base.get("buffers"),
        "algs": base.get("algs"),
        "solution": base.get("solution"),

        # detailed_props
        "move_count": extra.get("move_count"),
        "predicted_exec_time": extra.get("exec_time"),
        "tps": extra.get("tps"),
    }


def analyze_scramble():
    parser = argparse.ArgumentParser(
        description="Process a scramble and display cube analysis."
    )
    parser.add_argument("scramble", help="Scramble string to analyze (wrap in quotes)")
    args = parser.parse_args()

    pipeline = CubePipeline(args.scramble).run()

    print(f"Scramble: {args.scramble}")
    pipeline.scrambled_cube.print_cube()

    print("\nReconstruction (before optimization):")
    pipeline.solver.print_solution(pipeline.solution)

    print("\nBasic properties:")
    for k, v in pipeline.basic_props.items():
        print(f"{k}: {v}")

    print("\nExtra properties:")
    for k, v in pipeline.detailed_props.items():
        print(f"{k}: {v}")

    print("\nDetailed reconstruction:")
    for k, v in pipeline.detailed_reco.items():
        if 'Alg' in v:
            print(f"{k} // {v['Alg']} ({v['Mean']}s)")
        else:
            print(k)


if __name__ == "__main__":
    analyze_scramble()
