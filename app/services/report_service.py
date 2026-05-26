from __future__ import annotations

from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.schemas.comparison_schema import ComparisonItem


HIGH_RISK_FILL = PatternFill("solid", fgColor="F4CCCC")
MISSING_CONFLICT_FILL = PatternFill("solid", fgColor="FCE5CD")
HEADER_FILL = PatternFill("solid", fgColor="D9EAF7")


def generate_qc_report(
    case_id: str,
    comparison_items: list[ComparisonItem],
    output_path: str | Path,
) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    workbook = Workbook()
    summary = workbook.active
    summary.title = "Summary"
    field_qc = workbook.create_sheet("Field QC")

    _write_summary(summary, case_id, comparison_items)
    _write_field_qc(field_qc, comparison_items)

    workbook.save(path)
    return path


def _write_summary(sheet: Any, case_id: str, items: list[ComparisonItem]) -> None:
    counts = {
        "MATCH": 0,
        "SEMANTIC_MATCH": 0,
        "MISSING": 0,
        "CONFLICT": 0,
        "NEEDS_REVIEW": 0,
    }
    for item in items:
        if item.status in counts:
            counts[item.status] += 1
        if item.status == "PARTIAL_MATCH":
            counts["NEEDS_REVIEW"] += 1

    rows = [
        ("case_id", case_id),
        ("total fields", len(items)),
        ("match count", counts["MATCH"]),
        ("semantic match count", counts["SEMANTIC_MATCH"]),
        ("missing count", counts["MISSING"]),
        ("conflict count", counts["CONFLICT"]),
        ("needs review count", sum(1 for item in items if item.needs_review)),
    ]
    for row in rows:
        sheet.append(row)
    sheet.column_dimensions["A"].width = 26
    sheet.column_dimensions["B"].width = 32
    for cell in sheet[1]:
        cell.font = Font(bold=True)


def _write_field_qc(sheet: Any, items: list[ComparisonItem]) -> None:
    headers = [
        "Field Key",
        "Field Name",
        "SAE Report Value",
        "Medical Record Value",
        "Status",
        "Risk Level",
        "SAE Evidence",
        "Medical Record Evidence",
        "Needs Review",
        "Comment",
    ]
    sheet.append(headers)
    sheet.freeze_panes = "A2"
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="top")

    for item in items:
        sheet.append(
            [
                item.field_key,
                item.field_name,
                _stringify(item.sae_report_value),
                _stringify(item.medical_record_value),
                item.status,
                item.risk_level,
                item.sae_evidence,
                item.medical_record_evidence,
                item.needs_review,
                item.comment,
            ]
        )
        row = sheet.max_row
        fill = None
        if item.risk_level == "HIGH":
            fill = HIGH_RISK_FILL
        elif item.status in {"MISSING", "CONFLICT"}:
            fill = MISSING_CONFLICT_FILL
        if fill:
            for cell in sheet[row]:
                cell.fill = fill
        for cell in sheet[row]:
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    _auto_width(sheet)
    sheet.column_dimensions["G"].width = 45
    sheet.column_dimensions["H"].width = 45


def _stringify(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, list):
        return "; ".join(str(item) for item in value)
    return str(value)


def _auto_width(sheet: Any) -> None:
    for column in sheet.columns:
        max_length = 0
        column_letter = get_column_letter(column[0].column)
        for cell in column:
            if cell.value is not None:
                max_length = max(max_length, min(len(str(cell.value)), 60))
        sheet.column_dimensions[column_letter].width = max(max_length + 2, 12)
