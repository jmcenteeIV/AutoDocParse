import base64

import cv2
import numpy as np

from app.utils.image_io import cv2_array_to_png_base64


def _decode(b64: str) -> np.ndarray:
    raw = base64.b64decode(b64)
    return cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)


def test_encodes_valid_png_base64():
    img = np.full((100, 200, 3), 128, dtype=np.uint8)
    b64 = cv2_array_to_png_base64(img)
    decoded = _decode(b64)
    assert decoded.shape == (100, 200, 3)


def test_downscales_when_over_max_long_edge():
    img = np.zeros((3300, 2550, 3), dtype=np.uint8)
    b64 = cv2_array_to_png_base64(img, max_long_edge=1568)
    decoded = _decode(b64)
    assert max(decoded.shape[:2]) == 1568
    # Aspect ratio preserved (within rounding)
    assert abs(decoded.shape[1] / decoded.shape[0] - 2550 / 3300) < 0.01


def test_no_resize_when_under_max_long_edge():
    img = np.zeros((100, 200, 3), dtype=np.uint8)
    b64 = cv2_array_to_png_base64(img, max_long_edge=1568)
    decoded = _decode(b64)
    assert decoded.shape == (100, 200, 3)
