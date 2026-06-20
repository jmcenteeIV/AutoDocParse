import logging
import math
from typing import NamedTuple
import numpy as np
import cv2

from app.utils.geometry import bbox_iou, point_in_bbox
from app.models.document import CircleBlock

logger = logging.getLogger(__name__)


class CircleData(NamedTuple):
    bbox: list[int]  # [x, y, w, h] - bounding square
    center: list[int]
    radius: int
    checked: bool
    fill_ratio: float
    confidence: float


def detect_circles(
    gray: np.ndarray,
    binary: np.ndarray,
    text_blocks: list = None,
    checkbox_bboxes: list = None,
    min_radius: int = 6,
    max_radius: int = 25,
    fill_threshold: float = 0.18,
    text_iou_threshold: float = 0.3,
) -> list[CircleData]:
    """
    Detect filled circles (radio bubbles) using HoughCircles.
    Filters and suppress overlaps with text blocks and checkboxes.
    """
    if text_blocks is None:
        text_blocks = []
    if checkbox_bboxes is None:
        checkbox_bboxes = []

    blurred = cv2.medianBlur(gray, 5)

    circles = cv2.HoughCircles(
        blurred,
        cv2.HOUGH_GRADIENT,
        dp=1.2,
        minDist=20,
        param1=100,
        param2=30,
        minRadius=min_radius,
        maxRadius=max_radius,
    )

    if circles is None:
        return []

    circles = circles[0]

    candidates = []

    for cx, cy, radius in circles:
        cx, cy, radius = int(cx), int(cy), int(radius)

        center_bbox = [cx - radius, cy - radius, 2 * radius, 2 * radius]

        iou_with_text = max(
            (bbox_iou(center_bbox, [tb[0], tb[1], tb[2], tb[3]]) for tb in text_blocks),
            default=0.0,
        )
        if iou_with_text > text_iou_threshold:
            continue

        concentric_with_checkbox = any(
            abs(cx - (cb[0] + cb[2] // 2)) < radius
            and abs(cy - (cb[1] + cb[3] // 2)) < radius
            for cb in checkbox_bboxes
        )
        if concentric_with_checkbox:
            continue

        mask = np.zeros(binary.shape, dtype=np.uint8)
        cv2.circle(mask, (cx, cy), radius - 2, 255, -1)

        roi = binary & mask
        fill_ratio = np.count_nonzero(roi) / np.count_nonzero(mask) if np.count_nonzero(mask) > 0 else 0.0

        checked = fill_ratio > fill_threshold

        confidence = _compute_circle_confidence(gray, cx, cy, radius)

        bbox = [cx - radius, cy - radius, 2 * radius, 2 * radius]

        candidates.append(
            CircleData(
                bbox=bbox,
                center=[cx, cy],
                radius=radius,
                checked=checked,
                fill_ratio=float(fill_ratio),
                confidence=float(confidence),
            )
        )

    return candidates


def _compute_circle_confidence(gray: np.ndarray, cx: int, cy: int, radius: int) -> float:
    """Compute detector confidence based on edge alignment."""
    edges = cv2.Canny(gray, 100, 200)

    points_on_circle = 36
    edge_count = 0

    for i in range(points_on_circle):
        angle = 2 * math.pi * i / points_on_circle
        px = int(cx + radius * math.cos(angle))
        py = int(cy + radius * math.sin(angle))

        if 0 <= px < gray.shape[1] and 0 <= py < gray.shape[0]:
            if edges[py, px] > 0:
                edge_count += 1

    confidence = edge_count / points_on_circle
    return float(confidence)


def circle_data_to_model(circle: CircleData) -> CircleBlock:
    """Convert CircleData to CircleBlock model."""
    return CircleBlock(
        type="circle",
        bbox=circle.bbox,
        center=circle.center,
        radius=circle.radius,
        checked=circle.checked,
        fill_ratio=circle.fill_ratio,
        confidence=circle.confidence,
    )
