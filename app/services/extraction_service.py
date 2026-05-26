from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any

from app.schemas.extraction_schema import DocumentExtractionResult, ExtractedField


FIELD_NAMES: dict[str, str] = {
    "subject_id": "Subject ID",
    "sae_diagnosis": "SAE Diagnosis",
    "sae_start_date": "SAE Start Date",
    "sae_end_date": "SAE End Date",
    "admission_time": "Admission Time",
    "discharge_time": "Discharge Time",
    "chief_complaint": "Chief Complaint",
    "present_illness": "Present Illness",
    "past_history": "Past History",
    "personal_history": "Personal History",
    "admission_physical_exam_abnormal": "Admission Physical Exam Abnormal",
    "discharge_physical_exam_abnormal": "Discharge Physical Exam Abnormal",
    "lab_abnormal_items": "Lab Abnormal Items",
    "admission_diagnosis": "Admission Diagnosis",
    "treatment_process": "Treatment Process",
    "discharge_diagnosis": "Discharge Diagnosis",
    "discharge_status": "Discharge Status",
    "discharge_advice": "Discharge Advice",
    "medications": "Medications",
}

SECTION_LABELS: dict[str, list[str]] = {
    "chief_complaint": ["主诉", "chief complaint"],
    "present_illness": ["现病史", "病史", "present illness"],
    "past_history": ["既往史", "past history"],
    "personal_history": ["个人史", "personal history"],
    "admission_physical_exam_abnormal": ["入院体格检查", "入院查体", "体格检查"],
    "discharge_physical_exam_abnormal": ["出院体格检查", "出院查体"],
    "lab_abnormal_items": ["辅助检查", "实验室检查", "检验", "化验", "lab"],
    "treatment_process": ["治疗经过", "诊疗经过", "住院经过", "treatment"],
    "discharge_status": ["出院情况", "转归", "discharge status"],
    "discharge_advice": ["出院医嘱", "出院建议", "discharge advice"],
    "medications": ["用药", "药物", "medication"],
}

DIAGNOSIS_LABELS: dict[str, list[str]] = {
    "sae_diagnosis": ["SAE诊断", "严重不良事件诊断", "不良事件诊断", "诊断"],
    "admission_diagnosis": ["入院诊断"],
    "discharge_diagnosis": ["出院诊断"],
}

DATE_FIELD_LABELS: dict[str, list[str]] = {
    "sae_start_date": ["SAE开始日期", "开始日期", "发生日期", "起始日期"],
    "sae_end_date": ["SAE结束日期", "结束日期", "缓解日期", "终止日期"],
}

TIME_FIELD_LABELS: dict[str, list[str]] = {
    "admission_time": ["入院时间", "入院日期", "入院"],
    "discharge_time": ["出院时间", "出院日期", "出院"],
}

_FIELD_ORDER = list(FIELD_NAMES)


def extract_document_fields(
    document_type: str,
    document_name: str,
    pages: list[dict],
) -> DocumentExtractionResult:
    extracted: dict[str, ExtractedField] = {}
    for field_key in _FIELD_ORDER:
        found = _extract_field(field_key, document_type, document_name, pages)
        if found is None:
            found = _missing_field(field_key, document_name)
        extracted[field_key] = found

    return DocumentExtractionResult(
        document_type=document_type,  # type: ignore[arg-type]
        document_name=document_name,
        fields=[extracted[field_key] for field_key in _FIELD_ORDER],
    )


def normalize_date(value: str | None) -> str | None:
    if not value:
        return None
    text = value.strip()
    compact = re.search(r"(?<!\d)(20\d{2}|19\d{2})(\d{2})(\d{2})(?!\d)", text)
    if compact:
        return _safe_date(compact.group(1), compact.group(2), compact.group(3))

    # Accept normal Chinese dates and common mojibake around 年/月/日.
    pattern = re.compile(
        r"(20\d{2}|19\d{2})\s*(?:年|骞.|[-/.])?\s*(\d{1,2})\s*(?:月|鏈.|[-/.])?\s*(\d{1,2})\s*(?:日|鏃.)?"
    )
    match = pattern.search(text)
    if match:
        month = match.group(2)
        # Common PDF mojibake for "2024年10月1日" can surface as "2024骞?0鏈?1鏃?",
        # dropping the leading "1" in month 10.
        if month == "0" and ("骞?0" in text or "年0" in text):
            month = "10"
        return _safe_date(match.group(1), month, match.group(3))
    return None


def normalize_time(value: str | None) -> str | None:
    if not value:
        return None
    text = value.strip()
    match = re.search(r"(?<!\d)([01]?\d|2[0-3])\s*(?:[:：时時点點]|鏃.)\s*([0-5]?\d)?\s*(?:分|鍒.)?", text)
    if not match:
        return None
    hour = int(match.group(1))
    minute = int(match.group(2) or 0)
    return f"{hour:02d}:{minute:02d}"


def extract_diagnosis_list(text: str | None) -> list[str]:
    if not text:
        return []
    cleaned = _clean_text(text)
    cleaned = re.sub(r"(入院诊断|出院诊断|SAE诊断|诊断)\s*[:：]?", "", cleaned, flags=re.I)
    parts = re.split(r"(?:\d+\s*[.、．])|[;；\n]+", cleaned)
    diagnoses: list[str] = []
    for part in parts:
        item = part.strip(" ：:，,。.;；、\t\r\n")
        if not item or len(item) < 2:
            continue
        if item not in diagnoses:
            diagnoses.append(item)
    return diagnoses


def mock_llm_extract(field_key: str, pages: list[dict]) -> dict[str, Any] | None:
    """Deterministic placeholder for later LLM integration; it never returns unanchored facts."""
    labels = SECTION_LABELS.get(field_key, [])
    for page in pages:
        section = _extract_section(page.get("text", ""), labels)
        if section:
            value: Any = section
            if field_key in {"lab_abnormal_items", "medications"}:
                value = _extract_list_items(section, field_key)
            if field_key.endswith("physical_exam_abnormal"):
                value = _extract_physical_exam_abnormal(section)
            if value:
                return {
                    "value": value,
                    "source_page": page.get("page"),
                    "evidence_text": _evidence(section),
                    "method": "mock_llm_section",
                    "confidence": 0.62,
                }
    return None


def _extract_field(
    field_key: str,
    document_type: str,
    document_name: str,
    pages: list[dict],
) -> ExtractedField | None:
    if field_key == "subject_id":
        return _extract_subject_id(field_key, document_name, pages)
    if field_key in DATE_FIELD_LABELS:
        return _extract_date_field(field_key, document_name, pages)
    if field_key in TIME_FIELD_LABELS:
        return _extract_time_field(field_key, document_name, pages)
    if field_key in DIAGNOSIS_LABELS:
        return _extract_diagnosis_field(field_key, document_name, pages)
    if field_key == "chief_complaint":
        return _extract_short_section(field_key, document_name, pages)

    result = mock_llm_extract(field_key, pages)
    if result:
        return ExtractedField(
            field_key=field_key,
            field_name=FIELD_NAMES[field_key],
            source_document=document_name,
            needs_review=False,
            **result,
        )
    return None


def _extract_subject_id(field_key: str, document_name: str, pages: list[dict]) -> ExtractedField | None:
    patterns = [
        r"(?:受试者编号|受试者号|病例号|病案号|subject\s*id|subject)\s*[:：]?\s*([A-Za-z0-9_-]{3,})",
        r"(?<!\d)(\d{5,8})(?!\d)",
    ]
    for page in pages:
        text = page.get("text", "")
        for pattern in patterns:
            match = re.search(pattern, text, flags=re.I)
            if match:
                return _field(field_key, document_name, match.group(1), page, match.group(0), "rule_subject", 0.82)
    return None


def _extract_date_field(field_key: str, document_name: str, pages: list[dict]) -> ExtractedField | None:
    labels = DATE_FIELD_LABELS[field_key]
    for page in pages:
        text = page.get("text", "")
        for label in labels:
            match = re.search(rf"{re.escape(label)}\s*[:：]?\s*([^\n\r，,；;。 ]{{6,30}})", text, flags=re.I)
            if match:
                normalized = normalize_date(match.group(1))
                if normalized:
                    return _field(field_key, document_name, normalized, page, match.group(0), "rule_date", 0.84)
    return _extract_first_date(field_key, document_name, pages)


def _extract_time_field(field_key: str, document_name: str, pages: list[dict]) -> ExtractedField | None:
    labels = TIME_FIELD_LABELS[field_key]
    for page in pages:
        text = page.get("text", "")
        for label in labels:
            match = re.search(rf"{re.escape(label)}\s*[:：]?\s*([^\n\r，,；;。]{{6,40}})", text, flags=re.I)
            if match:
                date = normalize_date(match.group(1))
                time = normalize_time(match.group(1))
                value = f"{date} {time}" if date and time else date or time
                if value:
                    return _field(field_key, document_name, value, page, match.group(0), "rule_datetime", 0.84)
    return None


def _extract_diagnosis_field(field_key: str, document_name: str, pages: list[dict]) -> ExtractedField | None:
    labels = DIAGNOSIS_LABELS[field_key]
    for page in pages:
        section = _extract_section(page.get("text", ""), labels)
        if section:
            diagnoses = extract_diagnosis_list(section)
            if diagnoses:
                return _field(field_key, document_name, diagnoses, page, section, "rule_diagnosis", 0.78)
    return None


def _extract_short_section(field_key: str, document_name: str, pages: list[dict]) -> ExtractedField | None:
    labels = SECTION_LABELS[field_key]
    for page in pages:
        section = _extract_section(page.get("text", ""), labels)
        if section:
            return _field(field_key, document_name, section, page, section, "rule_section", 0.75)
    return None


def _extract_first_date(field_key: str, document_name: str, pages: list[dict]) -> ExtractedField | None:
    for page in pages:
        text = page.get("text", "")
        for match in re.finditer(r"(20\d{2}|19\d{2})\D{0,3}\d{1,2}\D{0,3}\d{1,2}|(?<!\d)(20\d{6}|19\d{6})(?!\d)", text):
            normalized = normalize_date(match.group(0))
            if normalized:
                return _field(field_key, document_name, normalized, page, match.group(0), "rule_first_date", 0.55)
    return None


def _extract_section(text: str, labels: list[str]) -> str | None:
    if not text:
        return None
    normalized = text.replace("\r\n", "\n")
    next_heading = r"(?:\n\s*[\u4e00-\u9fffA-Za-z ]{2,18}\s*[:：])"
    for label in labels:
        pattern = re.compile(rf"{re.escape(label)}\s*[:：]?\s*(.+?)(?={next_heading}|\Z)", re.I | re.S)
        match = pattern.search(normalized)
        if match:
            section = _clean_text(match.group(1))
            if section:
                return section
    return None


def _extract_list_items(text: str, field_key: str) -> list[str]:
    if field_key == "lab_abnormal_items":
        lines = re.split(r"[\n；;。]", text)
        keywords = ["↑", "↓", "升高", "降低", "阳性", "阴性", "异常", "高于", "低于", "鈫", "鍗囬珮", "闄嶄綆", "闃虫", "闃存"]
        return [_clean_text(line) for line in lines if any(keyword in line for keyword in keywords)]
    return [item for item in re.split(r"[、,，；;\n]+", _clean_text(text)) if len(item.strip()) >= 2]


def _extract_physical_exam_abnormal(text: str) -> list[str]:
    keywords = ["异常", "粗", "湿啰音", "啰音", "欠佳", "阳性", "压痛", "水肿", "鍛煎惛", "婀挎", "娆犱匠"]
    lines = re.split(r"[；;。\n]", text)
    items = [_clean_text(line) for line in lines if any(keyword in line for keyword in keywords)]
    return items or ([_clean_text(text)] if text else [])


def _field(
    field_key: str,
    document_name: str,
    value: Any,
    page: dict,
    evidence: str,
    method: str,
    confidence: float,
) -> ExtractedField:
    return ExtractedField(
        field_key=field_key,
        field_name=FIELD_NAMES[field_key],
        value=value,
        source_document=document_name,
        source_page=page.get("page"),
        evidence_text=_evidence(evidence),
        method=method,
        confidence=confidence,
        needs_review=False,
    )


def _missing_field(field_key: str, document_name: str) -> ExtractedField:
    return ExtractedField(
        field_key=field_key,
        field_name=FIELD_NAMES[field_key],
        value=None,
        source_document=document_name,
        source_page=None,
        evidence_text=None,
        method="not_found",
        confidence=0.0,
        needs_review=True,
    )


def _safe_date(year: str, month: str, day: str) -> str | None:
    try:
        y, m, d = int(year), int(month), int(day)
        if not (1 <= m <= 12 and 1 <= d <= 31):
            return None
        return f"{y:04d}-{m:02d}-{d:02d}"
    except ValueError:
        return None


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip(" ：:，,。;；")


def _evidence(text: str, limit: int = 500) -> str:
    cleaned = _clean_text(text)
    return cleaned[:limit]


def text_similarity(left: str, right: str) -> float:
    return SequenceMatcher(None, _clean_text(left), _clean_text(right)).ratio()
