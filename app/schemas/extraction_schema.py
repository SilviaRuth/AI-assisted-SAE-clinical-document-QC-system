from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


DocumentType = Literal["sae_report", "medical_record"]


class ExtractedField(BaseModel):
    field_key: str
    field_name: str
    value: Any = None
    source_document: str
    source_page: int | None = None
    evidence_text: str | None = None
    method: str = "rule"
    confidence: float = Field(ge=0.0, le=1.0)
    needs_review: bool


class DocumentExtractionResult(BaseModel):
    document_type: DocumentType
    document_name: str
    fields: list[ExtractedField]
