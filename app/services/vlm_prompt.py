"""Shared prompt, JSON schema, and response parsing for both VLM legs (Ollama + Bedrock)."""
import json
import logging
import re
from typing import NamedTuple

from pydantic import ValidationError

from app.models.extraction import ExtractedField, NormalizedBBox

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a form-extraction AI. You are shown one page of a scanned form \
that has typed field labels and handwritten (or typed-in) responses.

TASK:
- For every label that has a visibly filled-in answer, emit one field object.
- "name" is the typed label converted to PascalCase (e.g. "Date of Birth:" -> "DateOfBirth"). \
Drop trailing colons and punctuation. Use generic field names; avoid overly specific ones.
- "value" is the transcribed answer exactly as written. Do NOT invent, assume, infer, or \
calculate values. Skip empty fields entirely - never emit placeholders, empty strings, or "N/A" \
unless literally written.
- For checkboxes or circled options, the value is the selected option text (e.g. "F", "Yes").
- "bbox" tightly encloses the ANSWER text (not the label), with coordinates normalized to 0-1 \
relative to page width/height: left, top, right, bottom. Require left < right and top < bottom.
- "confidence" is a number between 0 and 1 reflecting how certain you are of the transcription \
(handwriting legibility, ambiguity).
Return ONLY JSON matching the required schema, no other text."""

USER_PROMPT = "Extract all filled-in form fields from this page as JSON."

# Shared by Ollama's `format` parameter and Claude's structured outputs.
# No numeric minimum/maximum constraints (unsupported by Claude structured
# outputs) - ranges are enforced by the prompt and clamped in parse_page_payload.
FIELDS_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "fields": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "value": {"type": "string"},
                    "bbox": {
                        "type": "object",
                        "properties": {
                            "left": {"type": "number"},
                            "top": {"type": "number"},
                            "right": {"type": "number"},
                            "bottom": {"type": "number"},
                        },
                        "required": ["left", "top", "right", "bottom"],
                        "additionalProperties": False,
                    },
                    "confidence": {"type": "number"},
                },
                "required": ["name", "value", "bbox", "confidence"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["fields"],
    "additionalProperties": False,
}


class PageFields(NamedTuple):
    fields: list[ExtractedField]
    page_score: float


def _clamp(v: float) -> float:
    return max(0.0, min(1.0, float(v)))


def _to_pascal_case(name: str) -> str:
    """Normalize a field name to PascalCase, dropping punctuation."""
    words = re.split(r"[^0-9A-Za-z]+", name)
    words = [w for w in words if w]
    if not words:
        return name
    # Preserve existing intra-word capitalization (e.g. "DateOfBirth" stays intact)
    return "".join(w[0].upper() + w[1:] for w in words)


def _extract_json(raw_text: str) -> dict:
    """json.loads with one lenient repair pass (markdown fences / surrounding text)."""
    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        pass
    # Strip markdown fences and any text outside the outermost JSON object
    stripped = re.sub(r"```(?:json)?", "", raw_text)
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("No JSON object found in model output")
    return json.loads(stripped[start : end + 1])


def parse_page_payload(raw_text: str, page_number: int) -> PageFields:
    """
    Parse a VLM response into validated ExtractedFields plus a page-level score
    used as the escalation signal.

    Score: 0.0 on parse/validation failure or zero fields; otherwise
    mean(clamped confidences) * fraction of fields whose raw bbox was already sane.
    """
    try:
        payload = _extract_json(raw_text)
        raw_fields = payload["fields"]
        if not isinstance(raw_fields, list):
            raise ValueError("'fields' is not a list")
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
        logger.warning(f"Page {page_number}: unparseable VLM output: {e}")
        return PageFields(fields=[], page_score=0.0)

    fields: list[ExtractedField] = []
    sane_bboxes = 0

    for raw in raw_fields:
        try:
            name = str(raw["name"])
            value = str(raw["value"]).strip()
            bbox = raw["bbox"]
            confidence = float(raw["confidence"])
            left, top = float(bbox["left"]), float(bbox["top"])
            right, bottom = float(bbox["right"]), float(bbox["bottom"])
        except (KeyError, TypeError, ValueError):
            continue

        if not value:
            continue

        bbox_sane = (
            0 <= left < right <= 1 and 0 <= top < bottom <= 1
        )
        if bbox_sane:
            sane_bboxes += 1

        left, top = _clamp(left), _clamp(top)
        right, bottom = _clamp(right), _clamp(bottom)
        if left >= right or top >= bottom:
            continue  # degenerate after clamping

        try:
            fields.append(
                ExtractedField(
                    name=_to_pascal_case(name),
                    value=value,
                    page=page_number,
                    bbox=NormalizedBBox(left=left, top=top, right=right, bottom=bottom),
                    confidence=_clamp(confidence),
                )
            )
        except ValidationError:
            continue

    if not fields:
        return PageFields(fields=[], page_score=0.0)

    mean_confidence = sum(f.confidence for f in fields) / len(fields)
    valid_bbox_fraction = sane_bboxes / len(raw_fields) if raw_fields else 0.0
    return PageFields(fields=fields, page_score=mean_confidence * valid_bbox_fraction)
