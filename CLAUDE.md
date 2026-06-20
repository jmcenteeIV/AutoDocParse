# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Status

**AutoDocParse** is a self-hosted document parsing service using FastAPI, Tesseract OCR, and OpenCV. The v1 scaffold is complete with the core pipeline, API routes, and tests in place. See `PLAN.md` for architectural details and sequencing.

## Setup

### Prerequisites
- Python 3.11+
- System: `sudo apt-get install -y tesseract-ocr tesseract-ocr-eng`

### Local development
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -v
```

### Running the app
```bash
source .venv/bin/activate
uvicorn app.main:app --reload --port 8000 --workers 1
```

### Docker
```bash
docker build -t autodocparse .
docker run --rm -p 8000:8000 autodocparse
```

Or with docker-compose:
```bash
docker-compose up
```

## Common Commands

- **Run all tests:** `pytest -v`
- **Run specific test:** `pytest tests/unit/test_loader.py -v`
- **Lint:** `ruff check app tests`
- **Type check:** `mypy app`
- **Format:** `ruff format app tests`

## Architecture

- `app/api/` — HTTP routes (/health, /parse, /parse/async, /jobs/{id})
- `app/services/` — Pure pipeline (loader, rasterizer, preprocess, OCR, detectors, assemble)
- `app/models/` — Pydantic schemas (Document, Page, Block types)
- `app/workers/` — Async job management (in-memory v1)
- `app/utils/` — Geometry math, image I/O helpers
- `tests/` — Unit and integration tests

## Key Files

- `PLAN.md` — Complete implementation plan with API specs and detector algorithms
- `app/services/pipeline.py` — Main orchestration entry point
- `app/models/document.py` — Discriminated-union Block types (text|checkbox|circle)
- `app/config.py` — Tunables (thresholds, size limits, etc.)

## VS Code

The project has `editor.formatOnSave` enabled via `.vscode/settings.json`.
