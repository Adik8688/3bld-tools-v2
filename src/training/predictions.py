
import pickle
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = PROJECT_ROOT / "models" / "memo_model.pkl"

MEMO_FEATURES = [
    "twists",
    "flips",
    "parity",
    "corners",
    "edges",
    "total_algs",
    "difficulty",
    "buffers",
    "algs",
]


def load_memo_model():
    """Load the trained memo prediction model."""

    with MODEL_PATH.open("rb") as f:
        return pickle.load(f)


def predict_memo(model, props: dict) -> float:
    """Predict memo time for a single scramble from its properties."""

    features = pd.DataFrame([props])[MEMO_FEATURES]

    return float(model.predict(features)[0])


def predict_memo_batch(model, df) -> np.ndarray:
    """Predict memo times for multiple scrambles."""

    return model.predict(df[MEMO_FEATURES])
