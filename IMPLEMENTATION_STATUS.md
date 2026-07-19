# Hybrid Key-Value Form Extraction — `POST /extract`

## PROGRESS LOG (update after every step — source of truth for resuming)

- [x] 1a. `app/config.py` — extract settings added (ollama_host/model/timeout, bedrock_model/region, extract_confidence_threshold/max_pages/dpi, vlm_image_max_long_edge)
- [x] 1b. `app/utils/image_io.py` — `cv2_array_to_png_base64` + unit test (tests/unit/test_image_io.py, 3 passed)
- [x] 2. `app/models/extraction.py` (NormalizedBBox, ExtractedField, Extraction, ExtractTimings, ExtractResult)
- [x] 3. `app/services/vlm_prompt.py` + `tests/unit/test_vlm_prompt.py` (10 passed)
- [x] 4a. `app/services/vlm_local.py` + `tests/unit/test_vlm_local.py` (5 passed)
- [x] 4b. `app/services/vlm_claude.py` + `tests/unit/test_vlm_claude.py` (5 passed; anthropic 0.117.0 + httpx installed in .venv)
- [ ] 5. `app/services/field_extractor.py` + `tests/unit/test_field_extractor.py`
- [ ] 6. `app/api/routes_extract.py` + register in `app/main.py` + `tests/integration/test_extract_api.py`
- [ ] 7. deps (`anthropic[bedrock]`, httpx runtime) + docs (README/CLAUDE.md/PLAN.md/compose note)
- [ ] 8. `tests/integration/test_extract_goldens.py` + ruff/mypy/pytest green + live Ollama run

## Context

The current pipeline (`/parse`) outputs raw spatial blocks (text/checkbox/circle with pixel bboxes). The desired output — reference: `form_p1.json` — is semantic key-value extraction: the typed field label becomes `name`, the handwritten answer becomes `value`, with normalized bboxes and confidence. Tesseract cannot read the handwriting on these forms (goldens show garbage like `VOO~ 20- }007` for an SSN), so a VLM is required.

**Decided architecture** (with user):
- New `POST /extract` + `POST /extract/async` endpoints; `/parse` unchanged.
- **Hybrid two-leg extraction, per page:**
  1. **Local leg:** Ollama + `qwen2.5vl:3b` (fits the 4GB RTX 3050 Ti; model/host configurable). PHI never leaves the box on this leg.
  2. **Cloud fallback (HIPAA requirement):** Claude Sonnet 4.6 **via AWS Bedrock** (~$0.037/page, covered by the AWS BAA — Bedrock is HIPAA-eligible) — triggered per page when the local leg errors, returns unparseable JSON, or page confidence < threshold. Client: `AnthropicBedrockMantle` from the `anthropic` SDK; model ID `anthropic.claude-sonnet-4-6`; auth via the standard AWS credential chain + region.
- Output schema matches `form_p1.json` (`doc_type`, `model_used`, `extraction.fields[]`, `ocr: null`, `lora_used: null`, `debug_info`, real `timings`).
- HIPAA operational note (user responsibility, documented in README): accept the AWS BAA in AWS Artifact and keep PHI workloads on HIPAA-eligible services; the BAA itself is free.

## New files

| File | Purpose |
|---|---|
| `app/models/extraction.py` | `ExtractResult`, `Extraction`, `ExtractedField` (name, value, page, bbox{left,top,right,bottom} 0-1, confidence, `line_item_id: -1`), `ExtractTimings` |
| `app/services/vlm_prompt.py` | Shared `SYSTEM_PROMPT`/`USER_PROMPT`, shared `FIELDS_SCHEMA` JSON schema, `parse_page_payload(raw_text, page_number) -> PageFields(fields, page_score)` |
| `app/services/vlm_local.py` | Ollama client — plain `httpx` POST to `{host}/api/chat` with `format: FIELDS_SCHEMA`, `images: [png_b64]`, temp 0. Raises `LocalVLMError`. Optional injectable `httpx.Client` for tests |
| `app/services/vlm_claude.py` | Claude-on-Bedrock client — `AnthropicBedrockMantle(aws_region=...)`, base64 PNG image block + structured outputs `output_config={"format": {"type": "json_schema", "schema": FIELDS_SCHEMA}}` (supported on Bedrock). Handles `stop_reason == "refusal"`, fallback-disabled (`ClaudeUnavailableError` when no region/credentials configured), API errors |
| `app/services/field_extractor.py` | Orchestrator `extract_document(content, filename, mime_type, opts) -> ExtractResult` — mirrors `pipeline.py` |
| `app/api/routes_extract.py` | Sync + async routes, mirrors `routes_parse.py`; register router in `app/main.py` |
| `tests/unit/test_vlm_{prompt,local,claude}.py`, `tests/unit/test_field_extractor.py` | Both clients mocked (`httpx.MockTransport` / monkeypatched `anthropic.Anthropic`) |
| `tests/integration/test_extract_api.py` | TestClient with `extract_document` monkeypatched |
| `tests/integration/test_extract_goldens.py` | Phase-A golden generation like `test_pdf_goldens.py`; skips unless Ollama reachable; Bedrock-leg live test gated on AWS credentials + `AWS_REGION` (threshold forced high to guarantee escalation) |

## Modified files

- `app/config.py` — new settings: `ollama_host` (`http://localhost:11434`), `ollama_model` (`qwen2.5vl:3b`), `ollama_timeout_s` (120), `bedrock_model` (`anthropic.claude-sonnet-4-6`), `bedrock_region` (`str | None`, env `AWS_REGION`; fallback enabled iff set — AWS credentials resolve via the standard chain), `extract_confidence_threshold` (0.6), `extract_max_pages` (5, sync only), `vlm_image_max_long_edge` (1568), `extract_dpi` (200)
- `app/utils/image_io.py` — `cv2_array_to_png_base64(img, max_long_edge)` (INTER_AREA downscale → `cv2.imencode(".png")` → base64)
- `app/main.py` — include extract router
- `requirements.txt` / `pyproject.toml` — add `anthropic[bedrock]` (pulls boto3/botocore for SigV4), promote `httpx` to runtime dep (no `ollama` package, no `respx`)
- `README.md`, `CLAUDE.md`, `PLAN.md` — endpoint docs, env vars, `ollama pull qwen2.5vl:3b` prerequisite; optional commented `ollama` service note in `docker-compose.yml`

## Key design decisions

- **Reuse:** `loader.load_document`, `rasterizer.rasterize_document` (at `extract_dpi=200` — 300 is wasteful pre-downscale), `validate_sync_upload`, `job_store` + existing `GET /jobs/{id}`, `run_in_executor` pattern from `routes_parse.py`.
- **Prompt** (shared by both legs): extract only visibly filled fields; label → PascalCase `name`; transcribe value exactly, never invent; bbox tightly encloses the *answer*, normalized 0-1; per-field confidence 0-1; JSON only. Schema has **no numeric min/max constraints** (unsupported by Claude structured outputs) — clamping happens in `parse_page_payload`.
- **Escalation score:** parse/validation failure or zero fields → 0.0; else `mean(confidences) × valid_bbox_fraction`. Escalate when `< extract_confidence_threshold` or the local call raised.
- **Missing Bedrock config (`bedrock_region` unset / no AWS credentials):** fallback disabled, not fatal — keep local results, record `escalation_skipped: no_fallback_configured` in `debug_info.pages`, low `overall_confidence` signals degradation. 502 only if local leg hard-failed for every page.
- **`model_used`:** `"qwen2.5vl:3b"`, or `"qwen2.5vl:3b+anthropic.claude-sonnet-4-6"` if the Bedrock leg produced any page's final fields.
- **Timings:** real `perf_counter` measurements — `input_processing_ms`, `ocr_ms: 0`, `local_model_ms`, `fallback_model_ms`, `model_call_ms`, `total_ms`. Reference keys `autodetect_ms`/`prompt_selection_ms` dropped (stages don't exist here).

## Implementation order

1. Config + `cv2_array_to_png_base64` (+ test)
2. `app/models/extraction.py`
3. `vlm_prompt.py` (keystone) + tests
4. `vlm_local.py`, `vlm_claude.py` + tests
5. `field_extractor.py` + tests
6. Routes + `main.py` + integration tests
7. Deps + docs
8. Golden generation, live run against Ollama

## Verification

```bash
source .venv/bin/activate && pip install -r requirements-dev.txt
ruff check app tests && mypy app && pytest tests/unit -v
pytest tests/integration/test_extract_api.py -v
# Live (needs: ollama serve; ollama pull qwen2.5vl:3b)
pytest tests/integration/test_extract_goldens.py -v
# Manual e2e
uvicorn app.main:app --port 8000 --workers 1 &
curl -sf -X POST localhost:8000/extract -F "file=@tests/fixtures/pdfs/sarah_jenkins_forms.pdf;type=application/pdf" | python -m json.tool
# Force Bedrock fallback (expect model_used = qwen2.5vl:3b+anthropic.claude-sonnet-4-6)
EXTRACT_CONFIDENCE_THRESHOLD=1.0 AWS_REGION=us-east-1 uvicorn app.main:app --port 8000
```

Setup prerequisites (user machine): install Ollama in WSL2, `ollama pull qwen2.5vl:3b` (~3.2GB). For the fallback leg: AWS credentials configured (`aws configure` or env vars), `AWS_REGION` set, Bedrock model access enabled for Anthropic models in the AWS console, and (for HIPAA) the AWS BAA accepted in AWS Artifact.
