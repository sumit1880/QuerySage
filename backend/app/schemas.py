from typing import Any, Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    database: str
    model: str


class Recommendation(BaseModel):
    rule_id: str
    severity: Literal["low", "medium", "high"]
    issue: str
    evidence: dict[str, Any]
    suggestion: str
    benefit_and_limits: str


class AnalyzeRequest(BaseModel):
    sql: str = Field(..., min_length=1, max_length=5000)


class BenchmarkRequest(BaseModel):
    sql: str = Field(..., min_length=1, max_length=5000)


class AnalyzeResponse(BaseModel):
    query_id: str
    sql: str
    predicted_time_ms: float
    estimated_total_cost: float
    features: dict[str, float | int]
    plan: dict[str, Any]
    recommendations: list[Recommendation]
    bottleneck_count: int
    prediction_warning: str | None = None
    prediction_note: str


class BenchmarkResponse(AnalyzeResponse):
    actual_time_ms: float
    run_times_ms: list[float]
    warmup_time_ms: float
    prediction_error_ms: float
    abs_error_ms: float
    error_pct: float
    ratio: float
    planning_time_ms: float | None = None
    actual_rows: int | None = None
    shared_hit_blocks: int | None = None
    shared_read_blocks: int | None = None
    actual_plan: dict[str, Any]
    runtime_recommendations: list[Recommendation]


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


class ExampleVariant(BaseModel):
    index: int
    sql: str


class ExampleItem(BaseModel):
    id: str
    name: str
    category: str
    description: str
    variants: list[ExampleVariant]
