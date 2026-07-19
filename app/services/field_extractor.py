"""Hybrid key-value form extraction: local Ollama VLM with per-page Claude-on-Bedrock fallback."""
import logging
import time
from typing import NamedTuple

from app.config import settings
from app.models.extraction import ExtractResult, Extraction, ExtractTimings
from app.services import loader, rasterizer, vlm_claude, vlm_local
from app.services.vlm_local import LocalVLMError
from app.services.vlm_claude import ClaudeRefusalError, ClaudeUnavailableError, ClaudeVLMError
from app.services.vlm_prompt import SYSTEM_PROMPT, USER_PROMPT, PageFields
from app.utils.image_io import cv2_array_to_png_base64

logger = logging.getLogger(__name__)


class ExtractOptions(NamedTuple):
    dpi: int = 200
    max_pages: int | None = None  # None = no cap (async path)


def extract_document(
    content: bytes,
    filename: str,
    mime_type: str,
    opts: ExtractOptions = ExtractOptions(),
) -> ExtractResult:
    """
    Extract key-value form fields from a document.
    Local Ollama leg first; per page, escalate to Claude on Bedrock when the
    local leg errors or its page score falls below the confidence threshold.
    """
    t_start = time.perf_counter()

    loaded = loader.load_document(content, filename, mime_type)
    pages_arrays = rasterizer.rasterize_document(content, loaded.doc_type, opts.dpi)

    if opts.max_pages is not None and len(pages_arrays) > opts.max_pages:
        raise ValueError(
            f"Document has {len(pages_arrays)} pages; max is {opts.max_pages}"
        )

    page_images = [
        cv2_array_to_png_base64(img, settings.vlm_image_max_long_edge)
        for img in pages_arrays
    ]
    input_processing_ms = (time.perf_counter() - t_start) * 1000

    local_model_ms = 0.0
    fallback_model_ms = 0.0
    fallback_used = False
    local_hard_failures = 0
    all_fields = []
    pages_debug = []

    for page_idx, png_b64 in enumerate(page_images):
        page_number = page_idx + 1
        page_debug: dict = {"page": page_number, "leg": "local"}

        local_result: PageFields | None = None
        t_local = time.perf_counter()
        try:
            local_result = vlm_local.extract_page(
                png_b64,
                page_number,
                host=settings.ollama_host,
                model=settings.ollama_model,
                timeout_s=settings.ollama_timeout_s,
            )
            page_debug["page_score"] = local_result.page_score
        except LocalVLMError as e:
            logger.warning(f"Page {page_number}: local VLM failed: {e}")
            local_hard_failures += 1
            page_debug["local_error"] = str(e)
        local_model_ms += (time.perf_counter() - t_local) * 1000

        needs_escalation = (
            local_result is None
            or local_result.page_score < settings.extract_confidence_threshold
        )

        result = local_result
        if needs_escalation:
            page_debug["escalation_reason"] = (
                "local_error" if local_result is None else "low_score"
            )
            t_fallback = time.perf_counter()
            try:
                result = vlm_claude.extract_page(
                    png_b64,
                    page_number,
                    model=settings.bedrock_model,
                    region=settings.bedrock_region,
                )
                page_debug["leg"] = "fallback"
                fallback_used = True
            except ClaudeUnavailableError:
                page_debug["escalation_skipped"] = "no_fallback_configured"
            except (ClaudeRefusalError, ClaudeVLMError) as e:
                logger.warning(f"Page {page_number}: fallback failed: {e}")
                page_debug["fallback_error"] = str(e)
            fallback_model_ms += (time.perf_counter() - t_fallback) * 1000

        if result is not None:
            all_fields.extend(result.fields)
        pages_debug.append(page_debug)

    if local_hard_failures == len(page_images) and not fallback_used:
        raise RuntimeError("local model unavailable and no fallback configured")

    overall_confidence = (
        sum(f.confidence for f in all_fields) / len(all_fields) if all_fields else 0.0
    )
    model_used = settings.ollama_model
    if fallback_used:
        model_used += f"+{settings.bedrock_model}"

    total_ms = (time.perf_counter() - t_start) * 1000

    return ExtractResult(
        model_used=model_used,
        extraction=Extraction(
            fields=all_fields,
            overall_confidence=overall_confidence,
            page_count=len(page_images),
        ),
        debug_info={
            "system_prompt": SYSTEM_PROMPT,
            "user_prompt": USER_PROMPT,
            "pages": pages_debug,
        },
        timings=ExtractTimings(
            input_processing_ms=input_processing_ms,
            local_model_ms=local_model_ms,
            fallback_model_ms=fallback_model_ms,
            model_call_ms=local_model_ms + fallback_model_ms,
            total_ms=total_ms,
        ),
    )
