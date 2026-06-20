import logging
from typing import NamedTuple
import numpy as np
import cv2

from app.utils.geometry import bbox_iou
from app.models.document import CheckboxBlock

logger = logging.getLogger(__name__)


class CheckboxData(NamedTuple):
    bbox: list[int]
    checked: bool
    fill_ratio: float
    confidence: float


def detect_checkboxes(
    binary: np.ndarray,
    text_blocks: list = None,
    min_px: int = 10,
    max_px: int = 60,
    aspect_tolerance: float = 0.25,
    fill_threshold: float = 0.18,
    text_iou_threshold: float = 0.3,
) -> list[CheckboxData]:
    """
    Detect checkboxes in a binary image.
    Filters by geometry and suppress overlaps with text blocks.
    """
    if text_blocks is None:
        text_blocks = []

    contours, _ = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)

    candidates = []

    for contour in contours:
        area = cv2.contourArea(contour)
        if area < min_px * min_px:
            continue

        approx = cv2.approxPolyDP(
            contour, 0.04 * cv2.arcLength(contour, True), True
        )

        if len(approx) != 4:
            continue

        x, y, w, h = cv2.boundingRect(approx)

        if w < min_px or w > max_px or h < min_px or h > max_px:
            continue

        aspect = w / h if h > 0 else 0
        if not (1.0 - aspect_tolerance <= aspect <= 1.0 + aspect_tolerance):
            continue

        rect_area = w * h
        solidity = area / rect_area if rect_area > 0 else 0
        if solidity < 0.85:
            continue

        bbox = [x, y, w, h]

        iou_with_text = max(
            (bbox_iou(bbox, [tb[0], tb[1], tb[2], tb[3]]) for tb in text_blocks),
            default=0.0,
        )
        if iou_with_text > text_iou_threshold:
            continue

        roi = binary[y + 2 : y + h - 2, x + 2 : x + w - 2]
        if roi.size > 0:
            fill_ratio = np.count_nonzero(roi) / roi.size
        else:
            fill_ratio = 0.0

        checked = fill_ratio > fill_threshold

        confidence = _compute_checkbox_confidence(w, h, area, rect_area)

        candidates.append(
            CheckboxData(
                bbox=bbox,
                checked=checked,
                fill_ratio=float(fill_ratio),
                confidence=float(confidence),
            )
        )

    return candidates


def _compute_checkbox_confidence(
    w: int, h: int, area: float, rect_area: int
) -> float:
    """Compute detector confidence as a blend of geometry metrics."""
    aspect = w / h if h > 0 else 0
    squareness = 1.0 - abs(1.0 - aspect)
    solidity = area / rect_area if rect_area > 0 else 0

    confidence = (squareness * 0.5 + solidity * 0.5)
    return min(1.0, max(0.0, confidence))


def checkbox_data_to_model(block: CheckboxData) -> CheckboxBlock:
    """Convert CheckboxData to CheckboxBlock model."""
    return CheckboxBlock(
        type="checkbox",
        bbox=block.bbox,
        checked=block.checked,
        fill_ratio=block.fill_ratio,
        confidence=block.confidence,
    )
