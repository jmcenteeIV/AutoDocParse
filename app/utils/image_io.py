import base64
from io import BytesIO
import cv2
import numpy as np
from PIL import Image


def bytes_to_pil_image(content: bytes) -> Image.Image:
    """Convert bytes to PIL Image."""
    return Image.open(BytesIO(content))


def bytes_to_cv2_array(content: bytes) -> np.ndarray:
    """Convert bytes to OpenCV array (BGR)."""
    pil_img = bytes_to_pil_image(content)
    if pil_img.mode == "RGBA":
        pil_img = pil_img.convert("RGB")
    elif pil_img.mode == "L":
        pil_img = pil_img.convert("RGB")
    elif pil_img.mode != "RGB":
        pil_img = pil_img.convert("RGB")

    cv2_array = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
    return cv2_array


def pil_to_cv2_array(pil_img: Image.Image) -> np.ndarray:
    """Convert PIL Image to OpenCV array (BGR)."""
    if pil_img.mode == "RGBA":
        pil_img = pil_img.convert("RGB")
    elif pil_img.mode == "L":
        pil_img = pil_img.convert("RGB")
    elif pil_img.mode != "RGB":
        pil_img = pil_img.convert("RGB")

    cv2_array = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
    return cv2_array


def cv2_array_to_png_base64(img: np.ndarray, max_long_edge: int | None = None) -> str:
    """
    Encode an OpenCV array (BGR) as base64 PNG.
    If max_long_edge is set and the image is larger, downscale (preserving aspect)
    so max(h, w) == max_long_edge.
    """
    height, width = img.shape[:2]
    if max_long_edge is not None and max(height, width) > max_long_edge:
        scale = max_long_edge / max(height, width)
        new_size = (round(width * scale), round(height * scale))
        img = cv2.resize(img, new_size, interpolation=cv2.INTER_AREA)

    ok, buf = cv2.imencode(".png", img)
    if not ok:
        raise ValueError("Failed to encode image as PNG")
    return base64.b64encode(buf.tobytes()).decode("ascii")
