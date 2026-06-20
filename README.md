# AutoDocParse

A self-hosted HTTP service that ingests PDFs and images, extracts both typed and handwritten text using Tesseract OCR, detects filled checkboxes and circles via OpenCV, and returns a structured JSON representation of the document.

## Architecture

- **Stack:** Python 3.11+ with FastAPI
- **OCR:** Self-hosted Tesseract + OpenCV (no cloud APIs)
- **Processing:** Hybrid sync/async with in-memory job registry
- **Persistence:** Stateless v1 (no database or object storage)

## Features

- Extract typed and handwritten text from PDFs and images
- Detect and report checkbox/radio button fill states
- Return structured JSON with bounding boxes and confidence scores
- Sync API for small documents, async for large ones

## Known Limitations

1. **Handwriting accuracy is mediocre** — Tesseract LSTM is trained primarily on printed text. Per-word confidence scores are returned so you can filter low-confidence results.
2. **In-memory job store doesn't survive restart** — Jobs are lost on process exit. Run with a single uvicorn worker (`--workers 1`).
3. **No auth / rate limiting in v1** — Designed for trusted/internal deployment.
4. **Detector heuristics** — Checkbox/circle detection uses geometric rules, not ML. Tune thresholds in `config.py` for unusual scans.
5. **PyMuPDF is AGPL** — Fine for self-hosted use; reconsider if redistributing.

## Quick Start

### Prerequisites

```bash
sudo apt-get install -y tesseract-ocr tesseract-ocr-eng
```

### Local Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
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

## API

### `GET /health`

Returns the server status and Tesseract version.

```bash
curl http://localhost:8000/health
```

Response:
```json
{"status": "ok", "tesseract_version": "5.x.x"}
```

### `POST /parse` (sync)

Parse small documents synchronously (≤ 10 MB, ≤ 5 pages for PDFs).

```bash
curl -X POST http://localhost:8000/parse \
  -F "file=@document.pdf"
```

### `POST /parse/async` (async)

Parse large documents asynchronously.

```bash
curl -X POST http://localhost:8000/parse/async \
  -F "file=@document.pdf"
```

Returns:
```json
{"job_id": "...", "status": "pending", "status_url": "/jobs/{job_id}"}
```

### `GET /jobs/{job_id}`

Poll the status of an async job.

```bash
curl http://localhost:8000/jobs/{job_id}
```

## Testing

```bash
pip install -r requirements-dev.txt
pytest -v
```

## Development

See `PLAN.md` for implementation details and sequencing.
