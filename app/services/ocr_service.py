from __future__ import annotations

from functools import lru_cache
from pathlib import Path


def render_pdf_to_images(pdf_path: str | Path, output_dir: str | Path) -> list[str]:
    try:
        from pdf2image import convert_from_path  # type: ignore
    except ImportError as exc:
        raise RuntimeError("pdf2image is required for OCR fallback") from exc

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    images = convert_from_path(str(pdf_path), dpi=200)
    image_paths: list[str] = []
    for index, image in enumerate(images, start=1):
        image_path = output_path / f"page_{index}.png"
        image.save(image_path, "PNG")
        image_paths.append(str(image_path))
    return image_paths


@lru_cache(maxsize=1)
def _easyocr_reader():
    try:
        import easyocr  # type: ignore
    except ImportError as exc:
        raise RuntimeError("easyocr is required for OCR fallback") from exc
    return easyocr.Reader(["ch_sim", "en"], gpu=False)


def run_ocr_on_image(image_path: str | Path) -> dict:
    reader = _easyocr_reader()
    results = reader.readtext(str(image_path))
    pieces: list[str] = []
    confidences: list[float] = []
    for _, text, confidence in results:
        if text:
            pieces.append(str(text))
            confidences.append(float(confidence))
    return {
        "text": "\n".join(pieces),
        "confidence": sum(confidences) / len(confidences) if confidences else 0.0,
    }


def extract_pdf_with_ocr(pdf_path: str | Path) -> list[dict]:
    path = Path(pdf_path)
    image_dir = path.parent / f"{path.stem}_ocr_pages"
    image_paths = render_pdf_to_images(path, image_dir)
    pages: list[dict] = []
    for index, image_path in enumerate(image_paths, start=1):
        result = run_ocr_on_image(image_path)
        pages.append(
            {
                "page": index,
                "text": result["text"],
                "ocr_used": True,
                "ocr_confidence": result["confidence"],
            }
        )
    return pages
