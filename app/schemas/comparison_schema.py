from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel


ComparisonStatus = Literal[
    "MATCH",
    "SEMANTIC_MATCH",
    "PARTIAL_MATCH",
    "MISSING",
    "CONFLICT",
    "NEEDS_REVIEW",
]
RiskLevel = Literal["LOW", "MEDIUM", "HIGH"]


class ComparisonItem(BaseModel):
    field_key: str
    field_name: str
    sae_report_value: Any = None
    medical_record_value: Any = None
    status: ComparisonStatus
    risk_level: RiskLevel
    comment: str
    sae_evidence: str | None = None
    medical_record_evidence: str | None = None
    needs_review: bool
