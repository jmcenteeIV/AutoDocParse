import logging
import time
from typing import NamedTuple

from app.services import loader, rasterizer, preprocess, ocr, checkbox_detect, circle_detect, assemble
from app.models.document import Document
from app.config import settings

logger = logging.getLogger(__name__)


class ParseOptions(NamedTuple):
    dpi: int = 300
    languages: str = "eng"


def parse_document(
    content: bytes,
    filename: str,
    mime_type: str,
    opts: ParseOptions = ParseOptions(),
) -> Document:
    """
    Parse a document end-to-end.
    Returns a Document with all detected text, checkboxes, and circles.
    """
    start_time = time.time()

    loaded = loader.load_document(content, filename, mime_type)

    if loaded.doc_type == "pdf":
        page_count = rasterizer.get_pdf_page_count(content)
    else:
        page_count = 1

    pages_arrays = rasterizer.rasterize_document(content, loaded.doc_type, opts.dpi)

    pages_data = []

    for page_idx, img in enumerate(pages_arrays):
        page_number = page_idx + 1
        height, width = img.shape[:2]

        preprocessed = preprocess.preprocess_page(img)

        text_block_data_list = ocr.extract_text_blocks(
            preprocessed.gray, languages=opts.languages
        )

        text_blocks = [ocr.text_block_data_to_model(b) for b in text_block_data_list]
        text_bboxes = [b.bbox for b in text_block_data_list]

        checkbox_data_list = checkbox_detect.detect_checkboxes(
            preprocessed.binary,
            text_blocks=text_bboxes,
            min_px=settings.checkbox_min_px,
            max_px=settings.checkbox_max_px,
            aspect_tolerance=settings.checkbox_aspect_tolerance,
            fill_threshold=settings.fill_ratio_threshold,
            text_iou_threshold=settings.text_iou_suppression,
        )

        checkboxes = [checkbox_detect.checkbox_data_to_model(c) for c in checkbox_data_list]
        checkbox_bboxes = [c.bbox for c in checkbox_data_list]

        circle_data_list = circle_detect.detect_circles(
            preprocessed.gray,
            preprocessed.binary,
            text_blocks=text_bboxes,
            checkbox_bboxes=checkbox_bboxes,
            min_radius=settings.circle_min_radius,
            max_radius=settings.circle_max_radius,
            fill_threshold=settings.fill_ratio_threshold,
            text_iou_threshold=settings.text_iou_suppression,
        )

        circles = [circle_detect.circle_data_to_model(c) for c in circle_data_list]

        all_blocks = text_blocks + checkboxes + circles

        pages_data.append({
            "page_number": page_number,
            "width": width,
            "height": height,
            "blocks": all_blocks,
        })

    processing_ms = int((time.time() - start_time) * 1000)

    doc = assemble.assemble_document(
        filename=loaded.filename,
        mime_type=loaded.mime_type,
        page_count=page_count,
        pages_data=pages_data,
        processing_ms=processing_ms,
    )

    return doc
