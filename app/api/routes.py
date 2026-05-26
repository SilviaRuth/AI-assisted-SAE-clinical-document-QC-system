from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.schemas.comparison_schema import ComparisonItem
from app.schemas.extraction_schema import DocumentExtractionResult
from app.services.comparison_service import compare_extractions
from app.services.document_loader import extract_pdf_text_by_page
from app.services.extraction_service import extract_document_fields
from app.services.report_service import generate_qc_report

router = APIRouter(prefix="/cases", tags=["cases"])

DATA_DIR = Path("data")
UPLOAD_DIR = DATA_DIR / "uploads"
OUTPUT_DIR = DATA_DIR / "outputs"


def _ensure_dirs() -> None:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def _model_dump_jsonable(model: Any) -> dict[str, Any]:
    if hasattr(model, "model_dump"):
        return model.model_dump(mode="json")
    return model.dict()


async def _save_pdf(upload: UploadFile, destination: Path) -> str:
    if not upload.filename or not upload.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail=f"{upload.filename or 'file'} must be a PDF")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as out:
        shutil.copyfileobj(upload.file, out)
    return str(destination)


def _case_paths(case_id: str) -> dict[str, Path]:
    return {
        "upload_dir": UPLOAD_DIR / case_id,
        "output_dir": OUTPUT_DIR / case_id,
        "sae_report": UPLOAD_DIR / case_id / "sae_report.pdf",
        "medical_record": UPLOAD_DIR / case_id / "medical_record.pdf",
        "extraction_result": OUTPUT_DIR / case_id / "extraction_result.json",
        "comparison_result": OUTPUT_DIR / case_id / "comparison_result.json",
        "qc_report": OUTPUT_DIR / case_id / "qc_report.xlsx",
    }


@router.post("/upload")
async def upload_case(
    sae_report: UploadFile = File(...),
    medical_record: UploadFile = File(...),
) -> dict[str, Any]:
    _ensure_dirs()
    case_id = uuid.uuid4().hex
    paths = _case_paths(case_id)
    paths["upload_dir"].mkdir(parents=True, exist_ok=True)

    sae_path = await _save_pdf(sae_report, paths["sae_report"])
    medical_path = await _save_pdf(medical_record, paths["medical_record"])

    return {
        "case_id": case_id,
        "saved_file_paths": {
            "sae_report": sae_path,
            "medical_record": medical_path,
        },
    }


@router.post("/{case_id}/process")
def process_case(case_id: str) -> dict[str, Any]:
    paths = _case_paths(case_id)
    if not paths["sae_report"].exists() or not paths["medical_record"].exists():
        raise HTTPException(status_code=404, detail="Case upload files were not found")

    paths["output_dir"].mkdir(parents=True, exist_ok=True)

    sae_pages = extract_pdf_text_by_page(paths["sae_report"])
    medical_pages = extract_pdf_text_by_page(paths["medical_record"])

    sae_result = extract_document_fields("sae_report", paths["sae_report"].name, sae_pages)
    medical_result = extract_document_fields("medical_record", paths["medical_record"].name, medical_pages)
    comparison = compare_extractions(sae_result, medical_result)

    extraction_payload = {
        "case_id": case_id,
        "documents": [_model_dump_jsonable(sae_result), _model_dump_jsonable(medical_result)],
    }
    comparison_payload = {
        "case_id": case_id,
        "items": [_model_dump_jsonable(item) for item in comparison],
    }

    paths["extraction_result"].write_text(
        json.dumps(extraction_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    paths["comparison_result"].write_text(
        json.dumps(comparison_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    report_path = generate_qc_report(case_id, comparison, paths["qc_report"])

    return {
        "case_id": case_id,
        "extraction_result_path": str(paths["extraction_result"]),
        "comparison_result_path": str(paths["comparison_result"]),
        "report_path": str(report_path),
    }


@router.get("/{case_id}/result")
def get_case_result(case_id: str) -> dict[str, Any]:
    paths = _case_paths(case_id)
    if not paths["extraction_result"].exists() or not paths["comparison_result"].exists():
        raise HTTPException(status_code=404, detail="Case result was not found")
    return {
        "extraction": json.loads(paths["extraction_result"].read_text(encoding="utf-8")),
        "comparison": json.loads(paths["comparison_result"].read_text(encoding="utf-8")),
    }


@router.get("/{case_id}/report")
def get_case_report(case_id: str) -> FileResponse:
    paths = _case_paths(case_id)
    if not paths["qc_report"].exists():
        raise HTTPException(status_code=404, detail="Case report was not found")
    return FileResponse(
        paths["qc_report"],
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=f"{case_id}_qc_report.xlsx",
    )
