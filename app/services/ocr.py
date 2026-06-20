import logging
from typing import NamedTuple
import numpy as np
import pytesseract
from pytesseract import Output

from app.models.document import TextBlock, TextLine

logger = logging.getLogger(__name__)


class TextBlockData(NamedTuple):
    text: str
    bbox: list[int]  # [x, y, w, h]
    confidence: float
    lines: list["TextLineData"] | None = None


class TextLineData(NamedTuple):
    text: str
    bbox: list[int]
    confidence: float


def extract_text_blocks(
    img: np.ndarray, languages: str = "eng", psm: int = 6
) -> list[TextBlockData]:
    """
    Extract text blocks from an image using Tesseract OCR.
    Returns per-block and per-line bounding boxes with confidence scores.
    """
    try:
        config = f"--psm {psm}"
        data = pytesseract.image_to_data(
            img, output_type=Output.DICT, lang=languages, config=config
        )

        blocks = _group_into_blocks(data)
        return blocks

    except Exception as e:
        logger.error(f"OCR failed: {e}")
        raise


def _group_into_blocks(data: dict) -> list[TextBlockData]:
    """
    Group Tesseract output into blocks.
    Groups by (block_num, par_num, line_num).
    """
    if not data["text"] or len(data["text"]) == 0:
        return []

    block_dict = {}

    for idx in range(len(data["text"])):
        text = data["text"][idx].strip()
        if not text or data["conf"][idx] < 0:
            continue

        block_num = data["block_num"][idx]
        par_num = data["par_num"][idx]
        line_num = data["line_num"][idx]
        word_num = data["word_num"][idx]

        key = (block_num, par_num, line_num)

        if key not in block_dict:
            block_dict[key] = {
                "words": [],
                "x_min": float("inf"),
                "y_min": float("inf"),
                "x_max": 0,
                "y_max": 0,
                "conf_sum": 0,
                "conf_count": 0,
            }

        x = data["left"][idx]
        y = data["top"][idx]
        w = data["width"][idx]
        h = data["height"][idx]
        conf = data["conf"][idx]

        block_dict[key]["words"].append(
            {
                "text": text,
                "x": x,
                "y": y,
                "w": w,
                "h": h,
                "conf": conf,
            }
        )

        block_dict[key]["x_min"] = min(block_dict[key]["x_min"], x)
        block_dict[key]["y_min"] = min(block_dict[key]["y_min"], y)
        block_dict[key]["x_max"] = max(block_dict[key]["x_max"], x + w)
        block_dict[key]["y_max"] = max(block_dict[key]["y_max"], y + h)
        block_dict[key]["conf_sum"] += conf
        block_dict[key]["conf_count"] += 1

    blocks = []
    for key in sorted(block_dict.keys()):
        info = block_dict[key]
        words = info["words"]

        x_min = int(info["x_min"])
        y_min = int(info["y_min"])
        w = int(info["x_max"] - info["x_min"])
        h = int(info["y_max"] - info["y_min"])
        avg_conf = info["conf_sum"] / info["conf_count"] if info["conf_count"] > 0 else 0

        text_content = " ".join([w["text"] for w in words])

        lines = [
            TextLineData(
                text=w["text"],
                bbox=[w["x"], w["y"], w["w"], w["h"]],
                confidence=float(w["conf"]),
            )
            for w in words
        ]

        blocks.append(
            TextBlockData(
                text=text_content,
                bbox=[x_min, y_min, w, h],
                confidence=float(avg_conf),
                lines=lines,
            )
        )

    return blocks


def text_block_data_to_model(block: TextBlockData) -> "TextBlock":
    """Convert TextBlockData to TextBlock model."""
    from app.models.document import TextBlock

    lines = (
        [
            TextLine(
                bbox=line.bbox,
                content=line.text,
                confidence=line.confidence,
            )
            for line in block.lines
        ]
        if block.lines
        else None
    )

    return TextBlock(
        type="text",
        bbox=block.bbox,
        content=block.text,
        confidence=block.confidence,
        lines=lines,
    )
