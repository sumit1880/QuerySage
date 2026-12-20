import hashlib
from typing import Any

from app.explain import get_existing_indexes, get_table_stats, run_explain
from app.plan_features import extract_features, walk_nodes
from app.predictor import get_training_cost_range, predict_ms
from app.recommendations import analyze_plan
from app.validator import validate_sql

PREDICTION_NOTE = (
    "estimate from a Random Forest trained on this schema's benchmark data, "
    "not a guaranteed execution time"
)
EXTRAPOLATION_WARNING = (
    "plan cost is outside the range the model was trained on; "
    "the prediction is unreliable"
)


def compute_query_id(cleaned_sql: str) -> str:
    normalized = " ".join(cleaned_sql.split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:12]


def analyze_query(sql: str) -> dict[str, Any]:
    cleaned_sql = validate_sql(sql)
    plan = run_explain(cleaned_sql)
    features = extract_features(plan)

    relations = sorted(
        {
            node["Relation Name"]
            for node, _depth, _parent in walk_nodes(plan)
            if node.get("Relation Name")
        }
    )
    table_stats = get_table_stats(relations)
    existing_indexes = get_existing_indexes(relations)
    recommendations = analyze_plan(plan, table_stats, existing_indexes)

    return {
        "sql": cleaned_sql,
        "plan": plan,
        "features": features,
        "recommendations": [rec.model_dump() for rec in recommendations],
        "estimated_total_cost": features["total_cost"],
    }


def analyze_with_prediction(sql: str) -> dict[str, Any]:
    result = analyze_query(sql)
    features = result["features"]
    predicted_ms = round(predict_ms(features), 2)
    _min_cost, max_cost = get_training_cost_range()
    warning = (
        EXTRAPOLATION_WARNING
        if result["estimated_total_cost"] > max_cost
        else None
    )
    return {
        **result,
        "query_id": compute_query_id(result["sql"]),
        "predicted_time_ms": predicted_ms,
        "bottleneck_count": len(result["recommendations"]),
        "prediction_warning": warning,
        "prediction_note": PREDICTION_NOTE,
    }
