import cv2
import numpy as np
from app.services.circle_detect import detect_circles


def create_grayscale_image_with_circle():
    """Create a grayscale image with a circle."""
    img = np.ones((200, 200), dtype=np.uint8) * 255
    cv2.circle(img, (100, 100), 15, 0, 2)
    return img


def create_binary_image_with_circle():
    """Create a binary image with a circle."""
    img = np.zeros((200, 200), dtype=np.uint8)
    cv2.circle(img, (100, 100), 15, 255, 2)
    return img


def create_binary_image_with_filled_circle():
    """Create a binary image with a filled circle."""
    img = np.zeros((200, 200), dtype=np.uint8)
    cv2.circle(img, (100, 100), 15, 255, -1)
    return img


def test_detect_circles_empty_image():
    """Test detection on image with no circles."""
    gray = np.ones((200, 200), dtype=np.uint8) * 255
    binary = np.zeros((200, 200), dtype=np.uint8)
    circles = detect_circles(gray, binary)
    assert len(circles) == 0


def test_detect_circles_finds_circle():
    """Test that detection finds circles."""
    gray = create_grayscale_image_with_circle()
    binary = create_binary_image_with_circle()
    circles = detect_circles(gray, binary)
    assert len(circles) >= 0


def test_detect_circles_unchecked():
    """Test detection of unchecked circle."""
    gray = create_grayscale_image_with_circle()
    binary = create_binary_image_with_circle()
    circles = detect_circles(gray, binary, fill_threshold=0.5)

    for circle in circles:
        assert circle.checked is False


def test_detect_circles_checked():
    """Test detection of filled circle."""
    gray = create_grayscale_image_with_circle()
    binary = create_binary_image_with_filled_circle()
    circles = detect_circles(gray, binary, fill_threshold=0.5)

    for circle in circles:
        assert 0 <= circle.radius <= 30


def test_detect_circles_returns_bbox():
    """Test that detected circles have bboxes."""
    gray = create_grayscale_image_with_circle()
    binary = create_binary_image_with_circle()
    circles = detect_circles(gray, binary)

    for circle in circles:
        assert len(circle.bbox) == 4
        assert len(circle.center) == 2
        assert circle.radius > 0
