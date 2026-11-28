
from src.cube_utils.Pipeline import CubePipeline


def analyze_scramble(scramble: str) -> CubePipeline:
    """Run the complete cube analysis pipeline."""
    return CubePipeline(scramble).run()


def extract_scramble_features(pipeline: CubePipeline) -> dict:
    """Extract properties from an already analysed scramble."""

    base = pipeline.basic_props
    extra = pipeline.detailed_props

    return {
        # Basic properties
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

        # Detailed properties
        "move_count": extra.get("move_count"),
        "predicted_exec_time": extra.get("exec_time"),
        "tps": extra.get("tps"),
    }


def analyze_scramble_props(scramble: str) -> dict:
    """Analyse a scramble and return its extracted properties."""

    pipeline = analyze_scramble(scramble)
    return extract_scramble_features(pipeline)
