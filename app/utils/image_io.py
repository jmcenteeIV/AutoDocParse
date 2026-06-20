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
