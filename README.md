# AI-assisted SAE Clinical Document QC

MVP FastAPI service for evidence-grounded SAE clinical document quality control. It accepts one SAE summary report PDF and one hospital medical or discharge record PDF, extracts predefined SAE fields, compares the two documents, and writes JSON plus an Excel QC workbook.

The system assists document review only. It does not make medical judgments and does not replace clinical, safety, or regulatory review.

## Installation

```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

OCR fallback uses `pdf2image` and `easyocr`. `pdf2image` also requires Poppler to be installed and available on `PATH`.

## Run

```bash
uvicorn app.main:app --reload
```

Open the API docs at `http://127.0.0.1:8000/docs`.

## API Usage

Upload a case:

```bash
curl -X POST http://127.0.0.1:8000/cases/upload ^
  -F "sae_report=@SAE/SAE/111529-总结报告-细菌性肺炎.pdf" ^
  -F "medical_record=@SAE/SAE/111529-SAE病历.pdf"
```

Process the case:

```bash
curl -X POST http://127.0.0.1:8000/cases/{case_id}/process
```

Read JSON results:

```bash
curl http://127.0.0.1:8000/cases/{case_id}/result
```

Download or locate the Excel report:

```bash
curl -OJ http://127.0.0.1:8000/cases/{case_id}/report
```

## Expected Inputs

Both uploaded files must be PDFs:

- SAE summary report PDF
- Hospital medical record or discharge record PDF

PDFs with usable embedded text are parsed directly. Pages with empty, very short, or garbled text are eligible for OCR fallback.

## Outputs

Processing creates:

- `data/outputs/{case_id}/extraction_result.json`
- `data/outputs/{case_id}/comparison_result.json`
- `data/outputs/{case_id}/qc_report.xlsx`

Each non-null extracted field includes source evidence and page number. Missing fields are returned as `null` with `needs_review=true`.

The Excel workbook contains:

- `Summary`: total fields and status counts
- `Field QC`: field-by-field values, evidence, status, risk, review flags, and comments

High-risk rows and missing/conflict rows are highlighted.

## MVP Fields

The MVP extracts subject ID, SAE diagnosis and dates, admission/discharge time, complaint/history sections, abnormal physical exam and lab items, diagnoses, treatment process, discharge status/advice, and medications.

## Limitations

- Extraction is rule-first with a deterministic mock LLM placeholder for long sections.
- The mock LLM does not infer missing facts and only returns evidence-backed text sections.
- OCR depends on optional local OCR dependencies and may be unavailable until Poppler and EasyOCR are installed.
- Comparison is consistency-oriented and does not determine medical correctness or clinical causality.
