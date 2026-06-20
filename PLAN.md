# AutoDocParse — Implementation Plan

## Context

The repository at `/home/echon/git/AutoDocParse` is a greenfield project (only `CLAUDE.md` and `.vscode/settings.json` exist). The goal is to build **AutoDocParse**: a self-hosted HTTP service that accepts document uploads (PDFs and images), extracts both typed and handwritten text, detects filled checkboxes and circles, and returns a structured JSON representation of the document. v1 prioritizes a clean, on-prem-friendly architecture with no cloud dependencies — Tesseract + OpenCV do all the heavy lifting.

### Locked decisions
- **Stack:** Python 3.11+ with FastAPI.
- **OCR:** Self-hosted only — `pytesseract` + OpenCV. No cloud APIs, no LLMs.
- **Processing:** Hybrid — small docs sync, large docs async via FastAPI `BackgroundTasks` + in-memory job registry.
- **Persistence:** Stateless v1 — no DB, no object storage.

---

## 1. Project Layout

Feature-grouped, shallow tree. No premature abstractions.

```
AutoDocParse/
├── CLAUDE.md
├── README.md
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
├── Dockerfile
├── docker-compose.yml
├── .dockerignore
├── .gitignore
│
├── app/
│   ├── main.py                # FastAPI app factory, route registration, lifespan
│   ├── config.py              # Pydantic Settings — thresholds, limits, Tesseract path
│   ├── logging_config.py
│   │
│   ├── api/
│   │   ├── routes_parse.py    # POST /parse, POST /parse/async
│   │   ├── routes_jobs.py     # GET /jobs/{id}
│   │   ├── routes_health.py   # GET /health
│   │   └── dependencies.py    # File-size / content-type / page-count guards
│   │
│   ├── models/
│   │   ├── document.py        # Document, Page, Block (text|checkbox|circle), BBox
│   │   ├── jobs.py            # Job, JobStatus, JobResult
│   │   └── errors.py
│   │
│   ├── services/              # Pure pipeline — no FastAPI deps; unit-testable
│   │   ├── pipeline.py        # parse_document(bytes, filename, mime, opts) -> Document
│   │   ├── loader.py          # mime detection, route to PDF/image loader
│   │   ├── rasterizer.py      # PDF -> list[np.ndarray] @ DPI via PyMuPDF
│   │   ├── preprocess.py      # deskew, denoise, binarize (OpenCV)
│   │   ├── ocr.py             # pytesseract.image_to_data wrapper
│   │   ├── checkbox_detect.py # contour-based rect detection + fill heuristic
│   │   ├── circle_detect.py   # HoughCircles + fill heuristic
│   │   └── assemble.py        # merges OCR + checkbox + circle into Document
│   │
│   ├── workers/
│   │   └── job_store.py       # InMemoryJobStore singleton, asyncio.Lock-guarded
│   │
│   └── utils/
│       ├── geometry.py        # BBox math, IoU, suppression
│       └── image_io.py        # bytes -> np.ndarray helpers
│
├── tests/
│   ├── conftest.py            # Fixtures, TestClient
│   ├── fixtures/
│   │   ├── images/            # typed_clean.png, handwritten_note.png,
│   │   │                      # form_with_checkboxes.png, form_with_circles.png
│   │   ├── pdfs/              # single_page.pdf, multi_page_5.pdf
│   │   └── golden/            # *.json expected outputs (with tolerances)
│   ├── unit/                  # one file per services/ module
│   └── integration/           # test_parse_sync, test_parse_async, test_health
│
└── scripts/
    └── smoke.sh               # curl invocations against a running uvicorn
```

Why this shape: `api/` is thin (HTTP only). `services/` is the pure pipeline, callable from sync handlers, BackgroundTasks, or a future CLI. `workers/` owns job lifecycle so v2 can swap in Redis/RQ behind the same interface.

---

## 2. Dependencies

### Runtime (`requirements.txt`)

| Package | Pin | Purpose |
|---|---|---|
| `fastapi` | `~=0.115` | HTTP framework |
| `uvicorn[standard]` | `~=0.30` | ASGI server |
| `pydantic` | `~=2.7` | Models |
| `pydantic-settings` | `~=2.3` | Env-driven config |
| `python-multipart` | `~=0.0.9` | Required by FastAPI `UploadFile` |
| `pytesseract` | `~=0.3.10` | Tesseract binary wrapper |
| `opencv-python-headless` | `~=4.10` | Preprocessing + detection (no GUI libs — keeps Docker slim) |
| `numpy` | `~=1.26` | OpenCV array backbone |
| `Pillow` | `~=10.3` | Image I/O bridge for Tesseract |
| `PyMuPDF` | `~=1.24` | PDF rasterization (see decision below) |

### Dev (`requirements-dev.txt`)
`pytest`, `pytest-asyncio`, `httpx` (TestClient backend), `ruff`, `mypy`.

### Decision — PyMuPDF over pdf2image
- **One fewer system dep.** PyMuPDF ships MuPDF in the wheel; `pdf2image` requires `poppler-utils` via apt.
- **Faster.** No subprocess-per-page overhead.
- **Direct numpy interop.** `page.get_pixmap(dpi=300).samples` → reshape → straight into OpenCV.
- **AGPL caveat.** Fine for self-hosted internal use. Document in README; fall back to `pdf2image` if redistribution becomes a concern.

### Decision — Tesseract for OCR, honest about handwriting
- Use `pytesseract.image_to_data(img, output_type=Output.DICT, config="--psm 6")` to get per-word `text`, `left/top/width/height`, `conf`, and `block_num/par_num/line_num/word_num` for grouping.
- Group rows into lines/blocks by `(block_num, par_num, line_num)`; union bboxes.
- **Handwriting:** Tesseract LSTM is trained on printed text — handwriting accuracy is mediocre. v1 runs the same pass on everything, surfaces per-word `confidence`, and documents the limitation. No separate handwriting branch.

### Decision — FastAPI `BackgroundTasks` over Celery/RQ
A real broker would be architecturally inconsistent with the chosen in-memory job store (worker would need shared memory anyway). `BackgroundTasks` runs in-process, mutates the job store directly, zero infra. Wrap pipeline calls in `asyncio.to_thread(...)` so CPU-bound OCR doesn't block the event loop. A small `ThreadPoolExecutor` (e.g., `max_workers=2`) bounds concurrent work.

### System dependencies
- `tesseract-ocr`, `tesseract-ocr-eng` (apt).
- *No poppler needed* (PyMuPDF chosen).
- `libgl1` *not* needed (we use `opencv-python-headless`).

---

## 3. API Surface

### `GET /health`
`200 {"status": "ok", "tesseract_version": "5.x.x"}`. Tesseract version fetched at startup via `pytesseract.get_tesseract_version()`; missing binary → fail fast.

### `POST /parse` — sync
- **Request:** `multipart/form-data` with field `file`. Optional form fields: `dpi` (default 300), `languages` (csv, default `eng`).
- **Validation (`api/dependencies.py`):**
  - `content-type` ∈ `{application/pdf, image/png, image/jpeg, image/tiff}`.
  - File size ≤ `MAX_SYNC_SIZE_MB` (default 10).
  - If PDF, `fitz.open(stream=...).page_count` ≤ `MAX_SYNC_PAGES` (default 5). O(1), no rasterization.
  - Exceeded → `413` with `{"error": "...", "use": "POST /parse/async"}`.
- **Response:** `200` + `Document` JSON (schema below).

### `POST /parse/async`
- Same upload shape, no upper limit in v1 (documented).
- Creates a `Job`, enqueues via `BackgroundTasks.add_task(...)`, returns `202 {"job_id", "status": "pending", "status_url": "/jobs/{id}"}`.

### `GET /jobs/{job_id}`
- Pending/running → `200` with `status`, timestamps.
- Succeeded → `200` with `result: <Document>`.
- Failed → `200` with `status: "failed"` and `error` envelope (200 because the lookup succeeded; the job didn't).
- Unknown id → `404`.

### Document JSON schema (Pydantic discriminated union on `type`)

```jsonc
{
  "source": {"filename": "form.pdf", "mime_type": "application/pdf", "page_count": 2},
  "pages": [
    {
      "page_number": 1,
      "width": 2480,                    // pixels at chosen DPI
      "height": 3508,
      "blocks": [
        {
          "type": "text",
          "bbox": [x, y, w, h],
          "content": "Patient Name: John Doe",
          "confidence": 92.4,           // 0-100, from Tesseract
          "language": "eng",
          "lines": [ /* optional line-level breakdown */ ]
        },
        {
          "type": "checkbox",
          "bbox": [x, y, w, h],
          "checked": true,
          "fill_ratio": 0.42,           // dark-pixel proportion inside box
          "confidence": 0.88            // geometric detector confidence
        },
        {
          "type": "circle",
          "bbox": [x, y, w, h],
          "center": [cx, cy],
          "radius": 14,
          "checked": false,
          "fill_ratio": 0.05,
          "confidence": 0.79
        }
      ]
    }
  ],
  "meta": {"processing_ms": 1842, "tesseract_version": "5.x.x", "pipeline_version": "1.0.0"}
}
```

`Literal["text"|"checkbox"|"circle"]` discriminator gives clean OpenAPI docs.

---

## 4. Pipeline Stages

Single entry point: `services.pipeline.parse_document(content, filename, mime, opts) -> Document`. Pure function (no I/O beyond given bytes). Easy to unit test.

| # | Stage | Module | Input → Output | Writes |
|---|---|---|---|---|
| 1 | Load | `loader.py` | bytes + mime → `LoadedDoc` | `source.{filename,mime_type,page_count}` |
| 2 | Rasterize | `rasterizer.py` | LoadedDoc → `list[np.ndarray]` @ DPI | per-page `{page_number,width,height}` |
| 3 | Preprocess | `preprocess.py` | page array → `gray`, `binary`, `deskew_angle`, original | (internal) |
| 4 | OCR | `ocr.py` | preprocessed page → `list[TextBlock]` | `pages[i].blocks += text_blocks` |
| 5 | Checkbox detect | `checkbox_detect.py` | preprocessed + text blocks (for IoU suppression) → `list[CheckboxBlock]` | `pages[i].blocks += checkbox_blocks` |
| 6 | Circle detect | `circle_detect.py` | preprocessed + text blocks → `list[CircleBlock]` | `pages[i].blocks += circle_blocks` |
| 7 | Assemble | `assemble.py` | per-page blocks + source meta → `Document` | full doc + `meta.processing_ms` |

Stages 4–6 are independent per page → parallelizable later. v1 runs sequentially for predictability. Cross-stage IoU suppression (in `utils/geometry.py`) prevents checkbox/circle detectors from firing on text glyphs like "O" or "□".

---

## 5. Checkbox & Circle Detection

All detection runs on the preprocessed binary image (ink = white/255, background = black/0). Preprocess does:
- Grayscale → `cv2.fastNlMeansDenoising(gray, h=10)` (or median blur).
- `cv2.adaptiveThreshold(..., ADAPTIVE_THRESH_GAUSSIAN_C, THRESH_BINARY_INV, blockSize=25, C=10)`.
- Deskew via `cv2.minAreaRect` on largest text contour OR Hough lines; rotate with `cv2.warpAffine` when `|angle| ≥ 0.5°`.

### Checkbox detection
1. `cv2.findContours(binary, RETR_LIST, CHAIN_APPROX_SIMPLE)`.
2. `cv2.approxPolyDP(c, epsilon=0.04 * arcLength, closed=True)` → keep 4-vertex polygons.
3. Filter:
   - Aspect ratio `0.8 ≤ w/h ≤ 1.25`.
   - Size `10 ≤ min(w,h) ≤ 60` px at 300 DPI (≈ 3–20 mm). Configurable.
   - Solidity `contour_area / bounding_rect_area > 0.85`.
   - IoU with any text block ≤ 0.3.
4. **Filled-state heuristic:** extract ROI minus a 2-px border inset → `fill_ratio = nonzero / total`. `checked = fill_ratio > FILL_THRESHOLD` (default `0.18`, tune on fixtures). Always emit `fill_ratio` so callers can re-threshold.
5. **Detector confidence:** weighted blend of squareness, solidity, border cleanliness → 0–1.

### Circle / radio-bubble detection
1. `gray_blurred = cv2.medianBlur(gray, 5)`.
2. `cv2.HoughCircles(gray_blurred, cv2.HOUGH_GRADIENT, dp=1.2, minDist=20, param1=100, param2=30, minRadius=6, maxRadius=25)`. `param2` is the most-sensitive knob — tune on fixtures.
3. Drop circles overlapping text (IoU > 0.3) or concentric with a detected checkbox (center within `r` px).
4. **Filled-state heuristic:** circular mask at `r-2` (excludes the outline) → `fill_ratio = (binary & mask).count / mask.area`. Same `FILL_THRESHOLD` default.
5. **Detector confidence:** sample 36 points on the predicted circle; fraction landing on `cv2.Canny` edges → 0–1.

### Tunables in `config.py` (env-overrideable via Pydantic Settings)
`CHECKBOX_MIN_PX`, `CHECKBOX_MAX_PX`, `CHECKBOX_ASPECT_TOLERANCE`, `CIRCLE_MIN_RADIUS`, `CIRCLE_MAX_RADIUS`, `FILL_RATIO_THRESHOLD`, `TEXT_IOU_SUPPRESSION`.

---

## 6. Sync vs Async Threshold

In `api/dependencies.py`, route to `/parse` only if **all** of:
- File size ≤ **10 MB**.
- If PDF: page count ≤ **5** (read O(1) via `fitz`).
- Image: trivially 1 page.

Otherwise `413` with `{"error": "Document too large for sync processing", "use": "POST /parse/async"}`.

### In-memory job store (`workers/job_store.py`)
- Module-level `JOBS: dict[str, Job]` + `asyncio.Lock`.
- API: `create`, `mark_running`, `mark_succeeded`, `mark_failed`, `get`.
- Optional TTL purge task started in FastAPI `lifespan` to bound memory.

### Limitations (documented in README + the 202 response body)
- Jobs lost on restart.
- Single-process only — run uvicorn with `--workers 1`.
- No result download after restart.

---

## 7. Testing Strategy (pytest)

### Unit — per pipeline stage
- `test_preprocess.py`: synthetic rotated image → deskew residual < 0.5°; noisy image → PSNR improves.
- `test_ocr.py`: `typed_clean.png` → exact text match, avg conf > 80. `handwritten_note.png` → assert *only* that some words come back and structure is valid (no correctness assertions — too brittle).
- `test_checkbox_detect.py`: load `form_with_checkboxes.png` with hand-labeled ground truth → assert count + per-checkbox checked state. Tolerate ±2 px bbox.
- `test_circle_detect.py`: same with `form_with_circles.png`.
- `test_assemble.py`: synthetic block lists → assert ordering rules and that IoU suppression removed expected overlaps.

### Integration — FastAPI `TestClient`
- `test_parse_sync.py`: POST small PDF → 200 + diff against golden (with tolerances).
- `test_parse_async.py`: POST 6-page PDF → 202 + `job_id`; poll until `succeeded`; diff against golden.
- `test_health.py`: 200 + Tesseract version present.
- Negative: `.txt` → 415; oversize PDF → 413 with `use` hint.

### Golden fixtures
Custom diff: ±2 px on bbox, ±5 on text confidence, exact match on text content (we control the fixture). One regenerate helper (`pytest --update-goldens`) for deliberate updates.

### What we don't test
- Handwriting correctness (engine-version-sensitive).
- Exact processing time (CI flakiness).

---

## 8. Verification

### Local (host install)
```
sudo apt-get install -y tesseract-ocr tesseract-ocr-eng
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000 --workers 1
```

Smoke (also in `scripts/smoke.sh`):
```
curl -s http://localhost:8000/health | jq

curl -s -X POST http://localhost:8000/parse \
  -F "file=@tests/fixtures/images/form_with_checkboxes.png" | jq '.pages[0].blocks | length'

curl -s -X POST http://localhost:8000/parse \
  -F "file=@tests/fixtures/pdfs/single_page.pdf" | jq '.pages[0].blocks[0]'

JOB=$(curl -s -X POST http://localhost:8000/parse/async \
       -F "file=@tests/fixtures/pdfs/multi_page_5.pdf" | jq -r .job_id)
curl -s http://localhost:8000/jobs/$JOB | jq '.status'   # poll until "succeeded"
curl -s http://localhost:8000/jobs/$JOB | jq '.result.pages | length'

# Negative: oversize sync should 413
curl -s -X POST http://localhost:8000/parse \
  -F "file=@tests/fixtures/pdfs/multi_page_5.pdf" -w "\n%{http_code}\n"
```

Tests: `pytest -q`.

### Docker (recommended for OCR reproducibility)

```dockerfile
FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
        tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
```

`docker build -t autodocparse . && docker run --rm -p 8000:8000 autodocparse`, then re-run the smoke tests. CI runs `pytest` inside the same image so Tesseract version matches across dev/CI/prod.

---

## 9. Known Limitations (document in README)

1. **Handwriting accuracy is mediocre** — Tesseract LSTM is printed-text-first. v1 surfaces per-word `confidence` instead of hiding it. Production handwriting would require swapping `ocr.py` for TrOCR / PaddleOCR-handwritten — designed-for but not built in v1.
2. **In-memory job store doesn't survive restart** and is incompatible with `--workers > 1`. The `JobStore` interface is intentionally narrow so v2 can drop in Redis/RQ.
3. **No auth / no rate limiting / no per-tenant quotas.** v1 is for trusted/internal deployment. Plug points: a FastAPI dependency for API keys, `slowapi` middleware for rate limits.
4. **Detectors are heuristic, not ML.** Unusual scans (very low DPI, heavy artifacts, non-rectangular hand-drawn checkboxes) degrade detection. Tunables in `config.py` are the escape hatch.
5. **PyMuPDF is AGPL.** Fine for self-hosted internal use. Reconsider if AutoDocParse is ever bundled into a redistributed product (fallback: `pdf2image` + poppler).
6. **CPU-bound, blocking OCR.** Even with `asyncio.to_thread`, throughput is bounded by single-threaded Tesseract; concurrency capped by a small `ThreadPoolExecutor`. Horizontal scaling requires real queue + workers (v2).
7. **Languages limited to installed Tesseract packs.** Default Docker image ships `eng` only; README documents how to add more.

---

## 10. Implementation Sequencing (suggested PRs)

Each step ends with a green test suite and a usable API surface.

1. **Scaffold** — `pyproject.toml`, project tree, `main.py` with just `/health`, Dockerfile. Container builds; `/health` returns Tesseract version.
2. **Image pipeline** — `loader.py` + `rasterizer.py` (image branch only) + `preprocess.py` with unit tests on image fixtures.
3. **OCR + sync API for images** — `ocr.py`, `pipeline.py`, `POST /parse` (image-only). Golden-test a typed image end-to-end.
4. **PDF support** — extend rasterizer via PyMuPDF; add page-count + size guards. Golden-test a small PDF.
5. **Detectors** — `checkbox_detect.py` + `circle_detect.py` with their fixtures; wire into pipeline + IoU suppression.
6. **Async path** — `workers/job_store.py`, `POST /parse/async`, `GET /jobs/{id}` via `BackgroundTasks`. Integration test the polling flow.
7. **Harden** — error envelope, request guards, structured logging, README + `scripts/smoke.sh`.

---

## Critical Files (to be created)

- `app/services/pipeline.py` — orchestration entry point
- `app/services/ocr.py` — Tesseract integration
- `app/services/checkbox_detect.py` — checkbox heuristics
- `app/services/circle_detect.py` — circle heuristics
- `app/services/preprocess.py` — deskew/denoise/binarize
- `app/api/routes_parse.py` — `/parse` + `/parse/async`
- `app/api/dependencies.py` — sync/async routing guards
- `app/workers/job_store.py` — in-memory job registry
- `app/models/document.py` — discriminated-union block schema
- `Dockerfile` — tesseract + python-slim
