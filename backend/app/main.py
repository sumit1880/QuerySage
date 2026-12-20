import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.analyzer import analyze_with_prediction
from app.benchmark import (
    BenchmarkBusyError,
    BenchmarkTooExpensiveError,
    run_benchmark,
)
from app.config import settings
from app.database import check_db_health
from app.explain import ExplainExecutionError, ExplainTimeoutError
from app.predictor import load_model
from app.query_catalog import CATALOG, render
from app.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    BenchmarkRequest,
    BenchmarkResponse,
    ErrorDetail,
    ErrorResponse,
    ExampleItem,
    ExampleVariant,
    HealthResponse,
)
from app.validator import SqlValidationError

logger = logging.getLogger(__name__)
_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_METRICS_PATH = _REPO_ROOT / "ml" / "model_metrics.json"
_HOLDOUT_PATH = _REPO_ROOT / "ml" / "holdout_results.json"


class ModelUnavailableError(Exception):
    pass


def _model_is_available() -> bool:
    try:
        load_model()
        return True
    except Exception:
        return False


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        load_model()
    except Exception as exc:
        logger.warning("Model unavailable at startup: %s", exc)
    yield


app = FastAPI(title="QuerySage", lifespan=lifespan)

allowed_origins = [
    origin.strip()
    for origin in settings.cors_origins.split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _error_response(status_code: int, code: str, message: str) -> JSONResponse:
    payload = ErrorResponse(error=ErrorDetail(code=code, message=message))
    return JSONResponse(status_code=status_code, content=payload.model_dump())


@app.exception_handler(SqlValidationError)
def handle_validation_error(_request: Request, exc: SqlValidationError):
    return _error_response(400, "invalid_sql", str(exc))


@app.exception_handler(ExplainTimeoutError)
def handle_timeout_error(_request: Request, exc: ExplainTimeoutError):
    return _error_response(408, "query_timeout", str(exc))


@app.exception_handler(BenchmarkTooExpensiveError)
def handle_too_expensive(_request: Request, exc: BenchmarkTooExpensiveError):
    return _error_response(422, "too_expensive", str(exc))


@app.exception_handler(BenchmarkBusyError)
def handle_benchmark_busy(_request: Request, exc: BenchmarkBusyError):
    return _error_response(429, "benchmark_busy", str(exc))


@app.exception_handler(ExplainExecutionError)
def handle_execution_error(_request: Request, exc: ExplainExecutionError):
    msg = str(exc)
    if "unreachable" in msg.lower():
        return _error_response(503, "database_unavailable", "Database is unreachable.")
    return _error_response(400, "query_error", msg)


@app.exception_handler(ModelUnavailableError)
@app.exception_handler(FileNotFoundError)
def handle_model_unavailable(_request: Request, _exc: Exception):
    return _error_response(503, "model_unavailable", "Prediction model is unavailable.")


@app.exception_handler(Exception)
def handle_unexpected_error(_request: Request, exc: Exception):
    logger.exception("Unhandled error in request: %s", exc)
    return _error_response(500, "internal_error", "An internal server error occurred.")


@app.get("/health", response_model=HealthResponse)
def health():
    db_ok = check_db_health()
    model_ok = _model_is_available()
    return HealthResponse(
        status="ok",
        database="ok" if db_ok else "unavailable",
        model="ok" if model_ok else "unavailable",
    )


@app.get("/examples", response_model=list[ExampleItem])
def examples():
    items: list[ExampleItem] = []
    for template in CATALOG:
        tid = template["id"]
        n_vars = len(template["variants"])
        indices = [0, n_vars // 2, n_vars - 1]
        variants = [
            ExampleVariant(index=idx, sql=render(tid, idx))
            for idx in indices
        ]
        items.append(
            ExampleItem(
                id=tid,
                name=template["name"],
                category=template["category"],
                description=template["description"],
                variants=variants,
            )
        )
    return items


@app.post("/analyze", response_model=AnalyzeResponse)
def analyze(body: AnalyzeRequest):
    return analyze_with_prediction(body.sql)


@app.post("/benchmark", response_model=BenchmarkResponse)
def benchmark(body: BenchmarkRequest):
    return run_benchmark(body.sql)


@app.get("/model/metrics")
def model_metrics():
    if not _METRICS_PATH.exists():
        raise ModelUnavailableError("Model metrics file not found.")
    try:
        payload = json.loads(_METRICS_PATH.read_text(encoding="utf-8"))
        if _HOLDOUT_PATH.exists():
            payload["holdout"] = json.loads(
                _HOLDOUT_PATH.read_text(encoding="utf-8")
            )
        return payload
    except Exception as exc:
        logger.exception("Failed to read model metrics: %s", exc)
        raise ModelUnavailableError("Failed to read model metrics.") from exc
