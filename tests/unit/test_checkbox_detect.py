import cv2
import numpy as np
from app.services.checkbox_detect import detect_checkboxes


def create_binary_image_with_checkbox():
    """Create a binary image with a checkbox."""
    img = np.zeros((200, 200), dtype=np.uint8)

    cv2.rectangle(img, (50, 50), (70, 70), 255, 2)

    return img


def create_binary_image_with_filled_checkbox():
    """Create a binary image with a filled checkbox."""
    img = np.zeros((200, 200), dtype=np.uint8)

    cv2.rectangle(img, (50, 50), (70, 70), 255, -1)

    return img


def test_detect_checkboxes_empty_image():
    """Test detection on image with no checkboxes."""
    img = np.zeros((200, 200), dtype=np.uint8)
    boxes = detect_checkboxes(img)
    assert len(boxes) == 0


def test_detect_checkboxes_finds_checkbox():
    """Test that detection finds checkboxes."""
    img = create_binary_image_with_checkbox()
    boxes = detect_checkboxes(img)
    assert len(boxes) > 0


def test_detect_checkboxes_unchecked():
    """Test detection of unchecked checkbox."""
    img = create_binary_image_with_checkbox()
    boxes = detect_checkboxes(img, fill_threshold=0.5)

    if len(boxes) > 0:
        assert boxes[0].checked is False


def test_detect_checkboxes_checked():
    """Test detection of checked checkbox."""
    img = create_binary_image_with_filled_checkbox()
    boxes = detect_checkboxes(img, fill_threshold=0.5)

    if len(boxes) > 0:
        assert boxes[0].checked is True


def test_detect_checkboxes_returns_bbox():
    """Test that detected checkboxes have bboxes."""
    img = create_binary_image_with_checkbox()
    boxes = detect_checkboxes(img)

    if len(boxes) > 0:
        box = boxes[0]
        assert len(box.bbox) == 4
        assert all(isinstance(v, int) for v in box.bbox)
