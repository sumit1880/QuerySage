from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from app.config import settings
from app.plan_features import FEATURE_NAMES

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_MODEL_CACHE: dict[str, Any] | None = None


def load_model() -> dict[str, Any]:
    global _MODEL_CACHE
    if _MODEL_CACHE is not None:
        return _MODEL_CACHE

    path = Path(settings.model_path)
    if not path.is_absolute():
        path = _REPO_ROOT / path
    if not path.exists():
        raise FileNotFoundError(f"Model artifact not found: {path}")

    artifact = joblib.load(path)
    if artifact.get("feature_names") != FEATURE_NAMES:
        raise ValueError("Model feature_names do not match FEATURE_NAMES")
    _MODEL_CACHE = artifact
    return artifact


def get_training_cost_range() -> tuple[float, float]:
    artifact = load_model()
    cost_range = artifact.get("training_total_cost_range") or {}
    return float(cost_range.get("min", 0.0)), float(cost_range.get("max", 0.0))


def predict_ms(features: dict[str, float | int]) -> float:
    artifact = load_model()
    row = pd.DataFrame(
        [[features[name] for name in FEATURE_NAMES]],
        columns=FEATURE_NAMES,
    )
    pred_log = float(artifact["model"].predict(row)[0])
    ms = float(np.expm1(pred_log)) if artifact.get("log_target", True) else pred_log
    return round(max(ms, 0.0), 3)
