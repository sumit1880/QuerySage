import statistics
import threading
from typing import Any

from app.analyzer import analyze_with_prediction
from app.config import settings
from app.explain import ExplainExecutionError, run_explain_analyze
from app.plan_features import extract_actuals
from app.recommendations import detect_row_mismatch

BENCHMARK_LOCK = threading.Lock()


class BenchmarkBusyError(Exception):
    pass


class BenchmarkTooExpensiveError(Exception):
    pass


def run_benchmark(sql: str) -> dict[str, Any]:
    if not BENCHMARK_LOCK.acquire(blocking=False):
        raise BenchmarkBusyError(
            "Another benchmark is already running; try again shortly."
        )
    try:
        analysis = analyze_with_prediction(sql)
        est_cost = float(analysis["estimated_total_cost"])
        if est_cost > settings.max_benchmark_cost:
            raise BenchmarkTooExpensiveError(
                f"Estimated plan cost ({est_cost:.1f}) exceeds benchmark limit "
                f"({settings.max_benchmark_cost:.0f})."
            )

        cleaned_sql = analysis["sql"]
        timeout_ms = settings.benchmark_timeout_ms

        warmup_plan = run_explain_analyze(cleaned_sql, timeout_ms=timeout_ms)
        warmup_raw = warmup_plan.get("Execution Time")
        if warmup_raw is None:
            raise ExplainExecutionError("Missing Execution Time in warm-up plan.")
        warmup_time_ms = round(float(warmup_raw), 3)

        measured_plans: list[dict[str, Any]] = []
        run_times_ms: list[float] = []
        for _ in range(3):
            plan = run_explain_analyze(cleaned_sql, timeout_ms=timeout_ms)
            exec_raw = plan.get("Execution Time")
            if exec_raw is None:
                raise ExplainExecutionError("Missing Execution Time in ANALYZE plan.")
            measured_plans.append(plan)
            run_times_ms.append(round(float(exec_raw), 3))

        actual_time_ms = round(float(statistics.median(run_times_ms)), 3)
        predicted_ms = float(analysis["predicted_time_ms"])
        prediction_error_ms = round(predicted_ms - actual_time_ms, 3)
        abs_error_ms = round(abs(prediction_error_ms), 3)
        denom = max(actual_time_ms, 1e-6)
        error_pct = round((abs_error_ms / denom) * 100.0, 2)
        ratio = round(predicted_ms / denom, 4)

        last_plan = measured_plans[-1]
        actuals = extract_actuals(last_plan)
        runtime_recs = [
            rec.model_dump() for rec in detect_row_mismatch(last_plan)
        ]

        return {
            **analysis,
            "actual_time_ms": actual_time_ms,
            "run_times_ms": run_times_ms,
            "warmup_time_ms": warmup_time_ms,
            "prediction_error_ms": prediction_error_ms,
            "abs_error_ms": abs_error_ms,
            "error_pct": error_pct,
            "ratio": ratio,
            "planning_time_ms": actuals["planning_time_ms"],
            "actual_rows": actuals["actual_rows"],
            "shared_hit_blocks": actuals["shared_hit_blocks"],
            "shared_read_blocks": actuals["shared_read_blocks"],
            "actual_plan": last_plan,
            "runtime_recommendations": runtime_recs,
        }
    finally:
        BENCHMARK_LOCK.release()
