# PDF Golden-Output Test for AutoDocParse

## Context

Three real form PDFs were added to `tests/fixtures/pdfs/`:
- `elena_rodriguez_forms.pdf` (4 pages, 406 KB)
- `marcus_thorne_forms.pdf` (4 pages, 359 KB)
- `sarah_jenkins_forms.pdf` (4 pages, 331 KB)

The user wants a two-phase workflow:

1. **Phase A (now):** A test that runs the pipeline over each PDF and writes the resulting JSON to `tests/fixtures/golden/<pdf_stem>.json`. The user then manually edits those JSONs to fix detection errors (wrong text, misclassified checkboxes, missed circles, etc.).
2. **Phase B (later):** The test is **changed** to read the corrected golden and assert that pipeline output matches it. This locks in OCR/detector regressions.

The user's wording — "we can change the test to verify the outputs" — is explicit that the test will be edited between phases, not switched via a flag. The plan honors that: Phase A ships a generation-only test; Phase B is documented as a small follow-up edit when the user is ready.

---

## File to create

`tests/integration/test_pdf_goldens.py`

This is the only new file. No production code changes.

---

## Phase A — generation (this PR)

### Behavior
- Parametrize over every PDF in `tests/fixtures/pdfs/*.pdf` (auto-discovery, so future PDFs are picked up without editing the test).
- For each PDF:
  1. Read bytes.
  2. Call `app.services.pipeline.parse_document(content, filename, "application/pdf")` — direct, no HTTP layer.
  3. Convert the returned `Document` to a dict via `doc.model_dump(mode="json")`.
  4. Strip volatile fields from `meta` so re-runs are diff-free: drop `processing_ms` and `tesseract_version`, keep `pipeline_version`.
  5. Write to `tests/fixtures/golden/<pdf_stem>.json` with `json.dumps(..., indent=2, sort_keys=False, ensure_ascii=False)`.
- Skip the whole module if Tesseract isn't installed (the pipeline calls `pytesseract.get_tesseract_version()` and would error). Use `pytest.importorskip` plus a try/except probe at module import time.

### Why direct call, not the HTTP API
- These 4-page PDFs would technically clear the current sync gate (`max_sync_pages=5`, `max_sync_size_mb=10`), but going through `TestClient` adds setup with no benefit for golden generation.
- Direct invocation also makes the test runnable as a standalone script later if the user wants.

### Why auto-discovery
- The user can drop additional form PDFs into `tests/fixtures/pdfs/` and the test picks them up. Saves edits on the next iteration.

### Skeleton

```python
# tests/integration/test_pdf_goldens.py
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
```

---

## Phase B — verification (future edit, do NOT ship yet)

When the user has finished hand-correcting the golden JSONs, replace the body of `test_generate_golden_for_pdf` with a verify version. The skeleton:

```python
@pytest.mark.parametrize("pdf_path", PDFS, ids=lambda p: p.stem)
def test_pdf_matches_golden(pdf_path: Path) -> None:
    from app.services.pipeline import parse_document

    golden_path = GOLDEN_DIR / f"{pdf_path.stem}.json"
    assert golden_path.exists(), f"Missing golden: {golden_path}"
    expected = json.loads(golden_path.read_text(encoding="utf-8"))

    content = pdf_path.read_bytes()
    doc = parse_document(content, pdf_path.name, "application/pdf")
    actual = _strip_volatile(doc.model_dump(mode="json"))

    assert actual == expected
```

The function name change (`test_generate_golden_for_pdf` → `test_pdf_matches_golden`) signals the mode flip clearly in test reports.

Phase B is intentionally a strict equality check for v1. If that proves brittle (OCR confidences shifting between Tesseract patch versions, bbox jitter), the user can loosen it later with a tolerance-aware diff — but only after they see real flakes; premature tolerance hides regressions.

---

## Critical files

- **`tests/integration/test_pdf_goldens.py`** — new, the only file created in Phase A.
- **`tests/fixtures/golden/`** — populated by the first run; the user edits files here manually.
- Reused (no edits):
  - `app/services/pipeline.py:17` — `parse_document` entry point
  - `app/models/document.py` — `Document.model_dump(mode="json")` for serialization

---

## Verification

```bash
# 1. Install Tesseract (one-time)
sudo apt-get install -y tesseract-ocr tesseract-ocr-eng

# 2. Run the new test (auto-skips if Tesseract missing)
source .venv/bin/activate
pytest tests/integration/test_pdf_goldens.py -v

# 3. Inspect generated goldens
ls tests/fixtures/golden/
head -50 tests/fixtures/golden/elena_rodriguez_forms.json

# 4. Other tests still pass
pytest -v
```

Expected after step 2: three new files in `tests/fixtures/golden/`, one per PDF, each containing the full `Document` JSON minus the two volatile `meta` fields. Each parametrized test case passes (writing is the only success criterion in Phase A).

---

## Notes

- **`.gitignore`** — goldens are intended to be checked in (they're the assertion target in Phase B). No `.gitignore` change needed.
- **Tesseract dependency** — the module-level skip keeps `pytest` green in environments without Tesseract (e.g., the current dev box). Once Tesseract is installed and the goldens are committed, Phase B will run and gate regressions on every CI run that has Tesseract.
- **Re-running Phase A** — running the test again overwrites the golden files. If the user has manually edited goldens and re-runs Phase A by mistake, their edits are lost. Mention in the test docstring; not worth a guard rail in v1.
- **Page count vs sync limit** — all three PDFs are 4 pages, which clears `max_sync_pages=5`. Direct `parse_document` calls bypass that gate entirely, so no concern.

---

# Hybrid Key-Value Form Extraction — `POST /extract`

## Context

The block-level `/parse` output cannot produce semantic key-value results for handwritten
forms — Tesseract's handwriting reads are unusable (see the goldens: `VOO~ 20- }007` for an
SSN). The target output shape is `form_p1.json` (repo root): typed field label → PascalCase
`name`, handwritten answer → `value`, with normalized 0-1 bboxes and per-field confidence.

**Constraint:** the forms contain PHI, so any cloud service in the pipeline must be
HIPAA-eligible (BAA-covered). This ruled out self-serve consumer APIs and drove the
Bedrock choice for the fallback leg.

## Architecture

Hybrid two-leg extraction, decided per page:

1. **Local leg** — Ollama running `qwen2.5vl:3b` (fits a 4GB GPU; host/model configurable
   via `OLLAMA_HOST` / `OLLAMA_MODEL`). PHI stays on-box for every page this leg handles.
2. **Cloud fallback** — Claude Sonnet 4.6 via **AWS Bedrock** (`anthropic.claude-sonnet-4-6`,
   ~$0.037/page, HIPAA-eligible under the free AWS BAA). Client: `AnthropicBedrockMantle`
   from the `anthropic` SDK; auth via the standard AWS credential chain; enabled iff
   `BEDROCK_REGION` is set.

**Escalation policy (per page):** escalate when the local leg errors, returns unparseable
JSON, or its page score `< extract_confidence_threshold` (default 0.6). Page score =
`mean(field confidences) × fraction of raw bboxes that were sane` (0.0 on parse failure or
zero fields). If the fallback is unconfigured, keep local results and record
`escalation_skipped: no_fallback_configured` in `debug_info.pages`; only error (502) when
the local leg hard-failed on every page and no fallback exists.

Both legs share one prompt and one JSON schema (`app/services/vlm_prompt.py`) — the schema
is passed as Ollama's `format` parameter and as Claude structured outputs
(`output_config.format.json_schema`; no numeric min/max constraints — values are clamped
in `parse_page_payload`).

## Modules

| File | Role |
|---|---|
| `app/models/extraction.py` | `ExtractResult` — mirrors `form_p1.json` (`doc_type`, `model_used`, `extraction.fields[]`, `ocr: null`, `lora_used: null`, `debug_info`, `timings`) |
| `app/services/vlm_prompt.py` | Shared prompt + `FIELDS_SCHEMA` + `parse_page_payload` (parse, clamp, PascalCase, page score) |
| `app/services/vlm_local.py` | Ollama client (plain httpx) |
| `app/services/vlm_claude.py` | Bedrock client (refusal + error handling) |
| `app/services/field_extractor.py` | Orchestrator: load → rasterize (200 DPI) → PNG base64 (downscaled to 1568px long edge) → per-page two-leg → assemble |
| `app/api/routes_extract.py` | `POST /extract` (sync, page-capped) + `POST /extract/async` (job store) |

`model_used` reports provenance: `"qwen2.5vl:3b"` or `"qwen2.5vl:3b+anthropic.claude-sonnet-4-6"`
when any page was served by the fallback. `timings` are real `perf_counter` measurements
(`input_processing_ms`, `local_model_ms`, `fallback_model_ms`, `model_call_ms`, `total_ms`).

## Config (env-overridable)

`ollama_host`, `ollama_model`, `ollama_timeout_s`, `bedrock_model`, `bedrock_region`,
`extract_confidence_threshold`, `extract_max_pages`, `extract_dpi`, `vlm_image_max_long_edge`.

## Operational prerequisites

- Local leg: `ollama serve` + `ollama pull qwen2.5vl:3b` (~3.2GB).
- Fallback leg: AWS credentials + `BEDROCK_REGION`, Bedrock model access enabled for
  Anthropic models, and (for HIPAA) the AWS BAA accepted in AWS Artifact.

## Testing

- Unit: both clients mocked (`httpx.MockTransport` for Ollama, stubbed
  `AnthropicBedrockMantle` for Bedrock); parser/scoring edge cases; orchestrator
  escalation paths.
- Integration: API-shape tests with the extractor monkeypatched; Phase-A golden generation
  (`tests/integration/test_extract_goldens.py`) skipped unless Ollama is reachable;
  Bedrock live test gated on AWS credentials.
