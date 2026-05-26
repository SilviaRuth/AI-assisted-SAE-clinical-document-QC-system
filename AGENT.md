You are working on a Python FastAPI project for an AI-assisted SAE clinical document QC system.

Project goal:
Build an MVP system that can process two uploaded PDF documents:
1. SAE summary report PDF
2. hospital medical record / discharge record PDF

The system should automatically:
- parse PDF text
- use OCR when the PDF has little or no embedded text
- extract predefined SAE-related fields
- attach source evidence for every extracted field
- compare fields between SAE report and medical record
- generate a structured JSON result and an Excel QC report

Important domain context:
This is for clinical trial SAE document review. The AI must NOT make medical judgments or invent facts. It should only extract, locate, annotate, and compare information based on source evidence. If a field cannot be found, return null and set needs_review=true.

Build the project with this structure:

sae-ai-qc/
  app/
    main.py
    api/
      routes.py
    services/
      document_loader.py
      ocr_service.py
      extraction_service.py
      comparison_service.py
      report_service.py
    schemas/
      extraction_schema.py
      comparison_schema.py
    prompts/
      sae_extraction_prompt.txt
      medical_record_extraction_prompt.txt
      comparison_prompt.txt
  data/
    uploads/
    outputs/
  tests/
  requirements.txt
  README.md

Tech stack:
- Python 3.10+
- FastAPI
- Pydantic
- PyMuPDF or pdfplumber for PDF text extraction
- pdf2image for PDF page rendering
- EasyOCR or PaddleOCR for OCR fallback
- openpyxl for Excel report generation
- python-dotenv for environment variables
- pytest for tests

Core API endpoints:
1. POST /cases/upload
   Input:
   - sae_report: PDF file
   - medical_record: PDF file
   Output:
   - case_id
   - saved file paths

2. POST /cases/{case_id}/process
   Process both documents:
   - parse text
   - OCR fallback if needed
   - extract fields from both documents
   - compare extracted fields
   - generate JSON and Excel report

3. GET /cases/{case_id}/result
   Return final extraction and comparison JSON.

4. GET /cases/{case_id}/report
   Return or locate the generated Excel report path.

Data model requirements:

Define ExtractedField with:
- field_key: str
- field_name: str
- value: Any
- source_document: str
- source_page: int | None
- evidence_text: str | None
- method: str
- confidence: float
- needs_review: bool

Define DocumentExtractionResult with:
- document_type: "sae_report" or "medical_record"
- document_name: str
- fields: list[ExtractedField]

Define ComparisonItem with:
- field_key: str
- field_name: str
- sae_report_value: Any
- medical_record_value: Any
- status: one of MATCH, SEMANTIC_MATCH, PARTIAL_MATCH, MISSING, CONFLICT, NEEDS_REVIEW
- risk_level: LOW, MEDIUM, HIGH
- comment: str
- sae_evidence: str | None
- medical_record_evidence: str | None
- needs_review: bool

Fields to extract for MVP:
- subject_id
- sae_diagnosis
- sae_start_date
- sae_end_date
- admission_time
- discharge_time
- chief_complaint
- present_illness
- past_history
- personal_history
- admission_physical_exam_abnormal
- discharge_physical_exam_abnormal
- lab_abnormal_items
- admission_diagnosis
- treatment_process
- discharge_diagnosis
- discharge_status
- discharge_advice
- medications

Implementation requirements:

1. document_loader.py
Implement:
- extract_pdf_text_by_page(pdf_path) -> list[dict]
  Return:
  [
    {"page": 1, "text": "...", "ocr_used": false},
    ...
  ]

- should_use_ocr(page_text: str) -> bool
  Use OCR if text is empty, too short, or contains mostly garbled characters.

2. ocr_service.py
Implement:
- render_pdf_to_images(pdf_path, output_dir) -> list[str]
- run_ocr_on_image(image_path) -> dict
  Return:
  {"text": "...", "confidence": 0.0}

- extract_pdf_with_ocr(pdf_path) -> list[dict]
  Return page-level OCR text.

3. extraction_service.py
Implement hybrid extraction:
- first apply deterministic regex/rule extraction for dates, diagnoses, subject id, chief complaint
- then use LLM-compatible prompt templates for long text extraction
- for now, implement a mock_llm_extract function that can be replaced later with a real LLM call
- every extracted field must include evidence_text and source_page if found
- do not hallucinate values

Rules:
- Chinese date formats such as 2024年10月01日 and 20241001 should be normalized to YYYY-MM-DD
- Time formats such as 13时43分 should be normalized to HH:mm
- Diagnosis lists like “1.细菌性肺炎；2.窦性心动过缓；3.胃炎” should become arrays
- Lab abnormal items should capture values with ↑, ↓, abnormal ranges, or keywords like 升高, 降低, 阴性, 阳性 when clinically relevant
- Physical exam abnormal items should capture abnormal phrases such as 双肺呼吸音粗, 湿性啰音, 精神欠佳, etc.

4. comparison_service.py
Implement:
- compare_extractions(sae_result, medical_result) -> list[ComparisonItem]

Comparison logic:
- If both values are empty: NEEDS_REVIEW
- If one side is empty: MISSING
- For dates: normalize and compare date portion first. If date same but one side has time, return SEMANTIC_MATCH with LOW risk.
- For diagnosis arrays: compare set overlap. Exact same set -> MATCH. Partial overlap -> PARTIAL_MATCH. Different major diagnosis -> CONFLICT.
- For long text fields: use simple similarity first. If similarity is high, SEMANTIC_MATCH. If low, NEEDS_REVIEW.
- High-risk fields:
  - sae_diagnosis
  - admission_time
  - discharge_time
  - admission_diagnosis
  - discharge_diagnosis
  - treatment_process
- If high-risk field conflicts, risk_level=HIGH.
- If field is missing, risk_level=MEDIUM unless it is high-risk, then HIGH.

5. report_service.py
Generate qc_report.xlsx with:
Sheet 1: Summary
- case_id
- total fields
- match count
- semantic match count
- missing count
- conflict count
- needs review count

Sheet 2: Field QC
Columns:
- Field Key
- Field Name
- SAE Report Value
- Medical Record Value
- Status
- Risk Level
- SAE Evidence
- Medical Record Evidence
- Needs Review
- Comment

Formatting:
- Freeze header row
- Auto width columns
- Highlight HIGH risk rows
- Highlight MISSING and CONFLICT rows
- Wrap evidence text columns

6. prompts/
Create three prompt files:

sae_extraction_prompt.txt:
Extract SAE report fields from the provided text. Return strict JSON only. Do not infer missing values. Every field must include value, evidence_text, source_page, confidence, and needs_review.

medical_record_extraction_prompt.txt:
Extract medical record fields from the provided hospital record text. Return strict JSON only. Do not infer missing values. Preserve original evidence snippets.

comparison_prompt.txt:
Compare extracted SAE report fields and medical record fields. Return strict JSON only. Do not make medical judgments. Only identify consistency, missing information, conflicts, or items needing review.

7. tests/
Create tests for:
- date normalization
- diagnosis list extraction
- admission/discharge time extraction
- comparison status logic
- report generation

8. README.md
Include:
- project overview
- installation
- how to run
- API usage examples
- expected input files
- output explanation
- limitations
- compliance note: AI assists document QC only and does not replace medical review

Acceptance criteria:
- The app starts with uvicorn app.main:app --reload
- /cases/upload accepts two PDF files
- /cases/{case_id}/process creates:
  - data/outputs/{case_id}/extraction_result.json
  - data/outputs/{case_id}/comparison_result.json
  - data/outputs/{case_id}/qc_report.xlsx
- Extraction result contains evidence_text for every non-null field
- Missing fields are marked needs_review=true
- Comparison result contains status and risk_level
- Excel report is readable and highlights risky rows
- Tests pass with pytest

Do not over-engineer. Build a clean MVP first. Use modular services and typed Pydantic schemas. Add comments where domain-specific logic is implemented.