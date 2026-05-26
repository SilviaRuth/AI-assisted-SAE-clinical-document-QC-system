from __future__ import annotations

import re
import unicodedata
from pathlib import Path


def should_use_ocr(page_text: str) -> bool:
    text = (page_text or "").strip()
    if len(text) < 30:
        return True

    chars = [ch for ch in text if not ch.isspace()]
    if not chars:
        return True

    replacement_ratio = sum(ch in {"�", "?", "\ufffd"} for ch in chars) / len(chars)
    control_ratio = sum(unicodedata.category(ch).startswith("C") for ch in chars) / len(chars)
    useful_ratio = sum(_is_useful_text_char(ch) for ch in chars) / len(chars)
    repeated_noise = bool(re.search(r"([^\w\s\u4e00-\u9fff])\1{8,}", text))

    return replacement_ratio > 0.12 or control_ratio > 0.05 or useful_ratio < 0.45 or repeated_noise


def extract_pdf_text_by_page(pdf_path: str | Path) -> list[dict]:
    path = Path(pdf_path)
    pages = _extract_with_pymupdf(path)
    if not pages:
        pages = _extract_with_pdfplumber(path)
    if not pages:
        raise RuntimeError(
            "No PDF text extraction backend is installed. Install PyMuPDF or pdfplumber."
        )

    if any(should_use_ocr(page["text"]) for page in pages):
        try:
            from app.services.ocr_service import extract_pdf_with_ocr

            ocr_pages = extract_pdf_with_ocr(path)
            if ocr_pages:
                merged_by_page = {page["page"]: page for page in pages}
                for ocr_page in ocr_pages:
                    existing = merged_by_page.get(ocr_page["page"], {"text": ""})
                    if should_use_ocr(existing.get("text", "")) and ocr_page.get("text"):
                        merged_by_page[ocr_page["page"]] = ocr_page
                pages = [merged_by_page[index] for index in sorted(merged_by_page)]
        except Exception:
            # OCR is an optional fallback for the MVP. Embedded extraction still returns what it found.
            pass

    return pages


def _extract_with_pymupdf(path: Path) -> list[dict]:
    try:
        import fitz  # type: ignore
    except ImportError:
        return []

    pages: list[dict] = []
    with fitz.open(path) as doc:
        for idx, page in enumerate(doc, start=1):
            pages.append({"page": idx, "text": page.get_text("text") or "", "ocr_used": False})
    return pages


def _extract_with_pdfplumber(path: Path) -> list[dict]:
    try:
        import pdfplumber  # type: ignore
    except ImportError:
        return []

    pages: list[dict] = []
    with pdfplumber.open(path) as pdf:
        for idx, page in enumerate(pdf.pages, start=1):
            pages.append({"page": idx, "text": page.extract_text() or "", "ocr_used": False})
    return pages


def _is_useful_text_char(ch: str) -> bool:
    if ch.isalnum():
        return True
    code = ord(ch)
    if 0x4E00 <= code <= 0x9FFF:
        return True
    return ch in "，。；：、（）()[]【】+-_/.:：%<>≤≥=年月日时分秒"
