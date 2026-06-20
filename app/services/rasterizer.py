import logging
from io import BytesIO
import numpy as np
import fitz
import cv2

from app.utils.image_io import bytes_to_cv2_array

logger = logging.getLogger(__name__)


def get_pdf_page_count(content: bytes) -> int:
    """Get page count from PDF bytes without full rasterization."""
    doc = fitz.open(stream=content, filetype="pdf")
    return len(doc)


def rasterize_pdf(content: bytes, dpi: int = 300) -> list[np.ndarray]:
    """
    Rasterize a PDF to a list of numpy arrays (BGR format).
    Each array represents one page at the specified DPI.
    """
    doc = fitz.open(stream=content, filetype="pdf")
    pages = []

    # Convert DPI to zoom factor (default 72 DPI)
    zoom = dpi / 72.0
    mat = fitz.Matrix(zoom, zoom)

    for page in doc:
        pix = page.get_pixmap(matrix=mat, alpha=False)
        img_data = pix.tobytes("ppm")
        img = cv2.imdecode(np.frombuffer(img_data, np.uint8), cv2.IMREAD_COLOR)
        pages.append(img)

    return pages


def rasterize_image(content: bytes, dpi: int = 300) -> list[np.ndarray]:
    """
    Rasterize an image to a list with a single numpy array.
    The image is returned in BGR format.
    Note: For images, dpi is informational; the image is used as-is.
    """
    img = bytes_to_cv2_array(content)
    return [img]


def rasterize_document(
    content: bytes, doc_type: str, dpi: int = 300
) -> list[np.ndarray]:
    """
    Rasterize a document (PDF or image) to a list of numpy arrays.
    """
    if doc_type == "pdf":
        return rasterize_pdf(content, dpi)
    elif doc_type == "image":
        return rasterize_image(content, dpi)
    else:
        raise ValueError(f"Unsupported document type: {doc_type}")
