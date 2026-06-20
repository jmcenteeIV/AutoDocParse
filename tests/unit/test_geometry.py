from app.utils.geometry import bbox_iou, point_in_bbox


def test_bbox_iou_no_overlap():
    bbox1 = [0, 0, 10, 10]
    bbox2 = [20, 20, 10, 10]
    assert bbox_iou(bbox1, bbox2) == 0.0


def test_bbox_iou_full_overlap():
    bbox1 = [0, 0, 10, 10]
    bbox2 = [0, 0, 10, 10]
    iou = bbox_iou(bbox1, bbox2)
    assert abs(iou - 1.0) < 0.01


def test_bbox_iou_partial_overlap():
    bbox1 = [0, 0, 10, 10]
    bbox2 = [5, 5, 10, 10]
    iou = bbox_iou(bbox1, bbox2)
    assert 0 < iou < 1


def test_point_in_bbox_inside():
    bbox = [0, 0, 10, 10]
    assert point_in_bbox((5, 5), bbox) is True


def test_point_in_bbox_outside():
    bbox = [0, 0, 10, 10]
    assert point_in_bbox((15, 15), bbox) is False
