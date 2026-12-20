import json
import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.plan_features import FEATURE_NAMES, extract_features  # noqa: E402
from app.predictor import load_model, predict_ms  # noqa: E402

FIXTURES_DIR = ROOT / "tests" / "fixtures"
CSV_PATH = ROOT / "ml" / "benchmark_data.csv"


def _load_fixture(name: str) -> dict:
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))


def test_model_artifact_loads_with_matching_features():
    artifact = load_model()
    assert artifact["feature_names"] == FEATURE_NAMES


def test_predict_ms_on_fixtures_and_ordering():
    pk_feats = extract_features(_load_fixture("pk_index_scan.json"))
    hash_feats = extract_features(_load_fixture("hash_join.json"))
    agg_feats = extract_features(_load_fixture("aggregate.json"))

    pk_pred = predict_ms(pk_feats)
    hash_pred = predict_ms(hash_feats)
    agg_pred = predict_ms(agg_feats)

    for val in (pk_pred, hash_pred, agg_pred):
        assert isinstance(val, float)
        assert math.isfinite(val)
        assert val >= 0.0

    assert pk_pred < hash_pred


def test_benchmark_csv_schema_and_cleanliness():
    assert CSV_PATH.exists()
    df = pd.read_csv(CSV_PATH)
    assert len(df) > 0

    meta_cols = ["state", "template_id", "variant_idx", "root_node_type"]
    target_cols = ["execution_time_ms", "time_min_ms", "time_max_ms"]
    expected_cols = [*meta_cols, *FEATURE_NAMES, *target_cols]
    assert list(df.columns) == expected_cols

    for col in FEATURE_NAMES:
        lower = col.lower()
        for banned in ("actual", "execution", "time", "buffer"):
            assert banned not in lower

    assert not df[FEATURE_NAMES].isna().any().any()
    assert not df["execution_time_ms"].isna().any()
