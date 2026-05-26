from openpyxl import load_workbook

from app.schemas.comparison_schema import ComparisonItem
from app.services.report_service import generate_qc_report


def test_report_generation_creates_readable_workbook(tmp_path):
    output = tmp_path / "qc_report.xlsx"
    generate_qc_report(
        "case-1",
        [
            ComparisonItem(
                field_key="sae_diagnosis",
                field_name="SAE Diagnosis",
                sae_report_value=["细菌性肺炎"],
                medical_record_value=None,
                status="MISSING",
                risk_level="HIGH",
                comment="One document is missing this field.",
                sae_evidence="SAE诊断：细菌性肺炎",
                medical_record_evidence=None,
                needs_review=True,
            )
        ],
        output,
    )

    workbook = load_workbook(output)
    assert workbook.sheetnames == ["Summary", "Field QC"]
    assert workbook["Summary"]["A1"].value == "case_id"
    assert workbook["Field QC"]["A2"].value == "sae_diagnosis"
    assert workbook["Field QC"].freeze_panes == "A2"
