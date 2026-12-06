from typing import Any, Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    database: str


class Recommendation(BaseModel):
    rule_id: str
    severity: Literal["low", "medium", "high"]
    issue: str
    evidence: dict[str, Any]
    suggestion: str
    benefit_and_limits: str
