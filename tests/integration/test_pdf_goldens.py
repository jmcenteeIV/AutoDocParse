"""
Golden-output test for the PDF parsing pipeline.

Phase A (current): runs `parse_document` over every PDF in
`tests/fixtures/pdfs/` and writes the JSON result to
`tests/fixtures/golden/<pdf_stem>.json`. The user then manually edits
those goldens to fix detection errors.

Phase B (future): the test will be changed to assert that pipeline
output matches the corrected goldens. See PLAN.md for the swap.

WARNING: re-running Phase A overwrites the golden files. If you have
manually edited goldens, don't re-run this until Phase B is in place.
"""

import json
from pathlib import Path

import pytest

PDF_DIR = Path(__file__).parent.parent / "fixtures" / "pdfs"
GOLDEN_DIR = Path(__file__).parent.parent / "fixtures" / "golden"
PDFS = sorted(PDF_DIR.glob("*.pdf"))

try:
    import pytesseract

    pytesseract.get_tesseract_version()
    TESSERACT_AVAILABLE = True
except Exception:
    TESSERACT_AVAILABLE = False

pytestmark = pytest.mark.skipif(
    not TESSERACT_AVAILABLE,
    reason="Tesseract not installed; install tesseract-ocr to generate goldens",
)


def _strip_volatile(doc_dict: dict) -> dict:
    """Remove timing- and env-dependent fields so re-runs produce stable JSON."""
    meta = doc_dict.get("meta", {})
    meta.pop("processing_ms", None)
    meta.pop("tesseract_version", None)
    return doc_dict


@pytest.mark.parametrize("pdf_path", PDFS, ids=lambda p: p.stem)
def test_generate_golden_for_pdf(pdf_path: Path) -> None:
    from app.services.pipeline import parse_document

    content = pdf_path.read_bytes()
    doc = parse_document(content, pdf_path.name, "application/pdf")

    payload = _strip_volatile(doc.model_dump(mode="json"))

    GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
    out_path = GOLDEN_DIR / f"{pdf_path.stem}.json"
    out_path.write_text(
        json.dumps(payload, indent=2, sort_keys=False, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    assert out_path.exists()
    assert out_path.stat().st_size > 0
