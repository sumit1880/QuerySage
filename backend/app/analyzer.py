from typing import Any

from app.explain import get_existing_indexes, get_table_stats, run_explain
from app.plan_features import extract_features, walk_nodes
from app.recommendations import analyze_plan
from app.validator import validate_sql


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
