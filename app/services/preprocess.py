import logging
import numpy as np
import cv2
from typing import NamedTuple

logger = logging.getLogger(__name__)


class PreprocessedPage(NamedTuple):
    gray: np.ndarray
    binary: np.ndarray
    deskew_angle: float
    original: np.ndarray


def preprocess_page(img: np.ndarray) -> PreprocessedPage:
    """
    Preprocess an image: deskew, denoise, and binarize.
    Returns grayscale, binary, deskew angle, and original arrays.
    """
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    denoised = cv2.fastNlMeansDenoising(gray, h=10)

    binary = cv2.adaptiveThreshold(
        denoised,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        blockSize=25,
        C=10,
    )

    deskew_angle = _estimate_deskew_angle(binary)

    if abs(deskew_angle) >= 0.5:
        h, w = binary.shape
        center = (w // 2, h // 2)
        rot_matrix = cv2.getRotationMatrix2D(center, deskew_angle, 1.0)
        deskewed = cv2.warpAffine(binary, rot_matrix, (w, h), borderValue=0)
    else:
        deskewed = binary
        deskew_angle = 0.0

    return PreprocessedPage(
        gray=denoised,
        binary=deskewed,
        deskew_angle=deskew_angle,
        original=img,
    )


def _estimate_deskew_angle(binary: np.ndarray) -> float:
    """
    Estimate the deskew angle of a binary image using contour analysis.
    Returns the angle in degrees (positive = clockwise).
    """
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    if not contours:
        return 0.0

    largest_contour = max(contours, key=cv2.contourArea)

    if cv2.contourArea(largest_contour) < 100:
        return 0.0

    rect = cv2.minAreaRect(largest_contour)
    angle = rect[2]

    if angle > 45:
        angle -= 90

    return float(angle)
