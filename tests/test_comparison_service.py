from app.schemas.extraction_schema import DocumentExtractionResult, ExtractedField
from app.services.comparison_service import compare_extractions
from app.services.extraction_service import FIELD_NAMES


def _doc(document_type, fields):
    values = []
    for key, value in fields.items():
        values.append(
            ExtractedField(
                field_key=key,
                field_name=FIELD_NAMES[key],
                value=value,
                source_document=f"{document_type}.pdf",
                source_page=1,
                evidence_text=str(value),
                method="test",
                confidence=1.0,
                needs_review=value is None,
            )
        )
    return DocumentExtractionResult(document_type=document_type, document_name=f"{document_type}.pdf", fields=values)


def test_comparison_date_same_day_with_time_is_semantic_match():
    result = compare_extractions(
        _doc("sae_report", {"admission_time": "2024-10-01"}),
        _doc("medical_record", {"admission_time": "2024-10-01 13:03"}),
    )
    item = next(row for row in result if row.field_key == "admission_time")
    assert item.status == "SEMANTIC_MATCH"
    assert item.risk_level == "LOW"


def test_comparison_missing_high_risk_field_is_high_risk():
    result = compare_extractions(
        _doc("sae_report", {"discharge_diagnosis": ["细菌性肺炎"]}),
        _doc("medical_record", {"discharge_diagnosis": None}),
    )
    item = next(row for row in result if row.field_key == "discharge_diagnosis")
    assert item.status == "MISSING"
    assert item.risk_level == "HIGH"


def test_comparison_diagnosis_partial_overlap():
    result = compare_extractions(
        _doc("sae_report", {"sae_diagnosis": ["细菌性肺炎", "胃炎"]}),
        _doc("medical_record", {"sae_diagnosis": ["细菌性肺炎"]}),
    )
    item = next(row for row in result if row.field_key == "sae_diagnosis")
    assert item.status == "PARTIAL_MATCH"
