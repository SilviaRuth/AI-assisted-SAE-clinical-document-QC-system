from __future__ import annotations

from typing import Any

from app.schemas.comparison_schema import ComparisonItem
from app.schemas.extraction_schema import DocumentExtractionResult, ExtractedField
from app.services.extraction_service import FIELD_NAMES, normalize_date, text_similarity


HIGH_RISK_FIELDS = {
    "sae_diagnosis",
    "admission_time",
    "discharge_time",
    "admission_diagnosis",
    "discharge_diagnosis",
    "treatment_process",
}

DATE_FIELDS = {"sae_start_date", "sae_end_date", "admission_time", "discharge_time"}
DIAGNOSIS_FIELDS = {"sae_diagnosis", "admission_diagnosis", "discharge_diagnosis"}


def compare_extractions(
    sae_result: DocumentExtractionResult,
    medical_result: DocumentExtractionResult,
) -> list[ComparisonItem]:
    sae_fields = {field.field_key: field for field in sae_result.fields}
    medical_fields = {field.field_key: field for field in medical_result.fields}
    items: list[ComparisonItem] = []

    for field_key, field_name in FIELD_NAMES.items():
        sae_field = sae_fields.get(field_key)
        medical_field = medical_fields.get(field_key)
        item = _compare_field(field_key, field_name, sae_field, medical_field)
        items.append(item)
    return items


def _compare_field(
    field_key: str,
    field_name: str,
    sae_field: ExtractedField | None,
    medical_field: ExtractedField | None,
) -> ComparisonItem:
    sae_value = sae_field.value if sae_field else None
    medical_value = medical_field.value if medical_field else None
    sae_empty = _empty(sae_value)
    medical_empty = _empty(medical_value)

    if sae_empty and medical_empty:
        return _item(field_key, field_name, sae_field, medical_field, "NEEDS_REVIEW", "MEDIUM", "Both documents are missing this field.", True)
    if sae_empty or medical_empty:
        risk = "HIGH" if field_key in HIGH_RISK_FIELDS else "MEDIUM"
        return _item(field_key, field_name, sae_field, medical_field, "MISSING", risk, "One document is missing this field.", True)

    if field_key in DATE_FIELDS:
        return _compare_dates(field_key, field_name, sae_field, medical_field)
    if field_key in DIAGNOSIS_FIELDS:
        return _compare_diagnoses(field_key, field_name, sae_field, medical_field)
    if isinstance(sae_value, list) or isinstance(medical_value, list):
        return _compare_lists(field_key, field_name, sae_field, medical_field)
    return _compare_text(field_key, field_name, sae_field, medical_field)


def _compare_dates(
    field_key: str,
    field_name: str,
    sae_field: ExtractedField,
    medical_field: ExtractedField,
) -> ComparisonItem:
    sae_text = str(sae_field.value)
    medical_text = str(medical_field.value)
    sae_date = normalize_date(sae_text) or sae_text[:10]
    medical_date = normalize_date(medical_text) or medical_text[:10]
    if sae_text == medical_text:
        return _item(field_key, field_name, sae_field, medical_field, "MATCH", "LOW", "Values match exactly.", False)
    if sae_date == medical_date:
        return _item(field_key, field_name, sae_field, medical_field, "SEMANTIC_MATCH", "LOW", "Date portions match; time granularity differs.", False)
    risk = "HIGH" if field_key in HIGH_RISK_FIELDS else "MEDIUM"
    return _item(field_key, field_name, sae_field, medical_field, "CONFLICT", risk, "Date values conflict.", True)


def _compare_diagnoses(
    field_key: str,
    field_name: str,
    sae_field: ExtractedField,
    medical_field: ExtractedField,
) -> ComparisonItem:
    sae_set = _value_set(sae_field.value)
    medical_set = _value_set(medical_field.value)
    if sae_set == medical_set:
        return _item(field_key, field_name, sae_field, medical_field, "MATCH", "LOW", "Diagnosis lists match.", False)
    overlap = sae_set & medical_set
    if overlap:
        return _item(field_key, field_name, sae_field, medical_field, "PARTIAL_MATCH", "MEDIUM", "Diagnosis lists partially overlap.", True)
    risk = "HIGH" if field_key in HIGH_RISK_FIELDS else "MEDIUM"
    return _item(field_key, field_name, sae_field, medical_field, "CONFLICT", risk, "No diagnosis overlap was found.", True)


def _compare_lists(
    field_key: str,
    field_name: str,
    sae_field: ExtractedField,
    medical_field: ExtractedField,
) -> ComparisonItem:
    sae_set = _value_set(sae_field.value)
    medical_set = _value_set(medical_field.value)
    if sae_set == medical_set:
        return _item(field_key, field_name, sae_field, medical_field, "MATCH", "LOW", "List values match.", False)
    if sae_set & medical_set:
        return _item(field_key, field_name, sae_field, medical_field, "PARTIAL_MATCH", "MEDIUM", "List values partially overlap.", True)
    return _item(field_key, field_name, sae_field, medical_field, "NEEDS_REVIEW", "MEDIUM", "List values need reviewer confirmation.", True)


def _compare_text(
    field_key: str,
    field_name: str,
    sae_field: ExtractedField,
    medical_field: ExtractedField,
) -> ComparisonItem:
    sae_text = str(sae_field.value)
    medical_text = str(medical_field.value)
    if sae_text == medical_text:
        return _item(field_key, field_name, sae_field, medical_field, "MATCH", "LOW", "Values match exactly.", False)
    similarity = text_similarity(sae_text, medical_text)
    if similarity >= 0.82:
        return _item(field_key, field_name, sae_field, medical_field, "SEMANTIC_MATCH", "LOW", f"Text similarity is high ({similarity:.2f}).", False)
    risk = "HIGH" if field_key in HIGH_RISK_FIELDS else "MEDIUM"
    return _item(field_key, field_name, sae_field, medical_field, "NEEDS_REVIEW", risk, f"Text similarity is low ({similarity:.2f}).", True)


def _item(
    field_key: str,
    field_name: str,
    sae_field: ExtractedField | None,
    medical_field: ExtractedField | None,
    status: str,
    risk_level: str,
    comment: str,
    needs_review: bool,
) -> ComparisonItem:
    return ComparisonItem(
        field_key=field_key,
        field_name=field_name,
        sae_report_value=sae_field.value if sae_field else None,
        medical_record_value=medical_field.value if medical_field else None,
        status=status,  # type: ignore[arg-type]
        risk_level=risk_level,  # type: ignore[arg-type]
        comment=comment,
        sae_evidence=sae_field.evidence_text if sae_field else None,
        medical_record_evidence=medical_field.evidence_text if medical_field else None,
        needs_review=needs_review,
    )


def _empty(value: Any) -> bool:
    return value is None or value == "" or value == [] or value == {}


def _value_set(value: Any) -> set[str]:
    values = value if isinstance(value, list) else [value]
    return {str(item).strip().lower() for item in values if str(item).strip()}
