def bbox_iou(bbox1: list[int], bbox2: list[int]) -> float:
    """
    Calculate Intersection over Union (IoU) for two bounding boxes.
    Each bbox is [x, y, w, h].
    """
    x1_min, y1_min, w1, h1 = bbox1
    x1_max, y1_max = x1_min + w1, y1_min + h1

    x2_min, y2_min, w2, h2 = bbox2
    x2_max, y2_max = x2_min + w2, y2_min + h2

    xi_min = max(x1_min, x2_min)
    yi_min = max(y1_min, y2_min)
    xi_max = min(x1_max, x2_max)
    yi_max = min(y1_max, y2_max)

    if xi_min >= xi_max or yi_min >= yi_max:
        return 0.0

    intersection = (xi_max - xi_min) * (yi_max - yi_min)
    union = (w1 * h1) + (w2 * h2) - intersection

    return intersection / union if union > 0 else 0.0


def point_in_bbox(point: tuple[int, int], bbox: list[int]) -> bool:
    """Check if a point [x, y] is inside a bbox [x, y, w, h]."""
    px, py = point
    x, y, w, h = bbox
    return x <= px <= x + w and y <= py <= y + h
