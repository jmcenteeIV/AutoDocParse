import cv2
import numpy as np
from app.services.preprocess import preprocess_page


def create_simple_image_array():
    """Create a simple test image as numpy array."""
    img = np.ones((200, 200, 3), dtype=np.uint8) * 255
    cv2.rectangle(img, (50, 50), (150, 150), (0, 0, 0), 2)
    cv2.putText(img, "Test", (70, 100), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
    return img


def test_preprocess_page_produces_outputs():
    """Test that preprocess_page produces all required outputs."""
    img = create_simple_image_array()
    result = preprocess_page(img)

    assert result.gray is not None
    assert result.binary is not None
    assert isinstance(result.deskew_angle, float)
    assert result.original is not None


def test_preprocess_page_gray_is_grayscale():
    """Test that gray output is actually grayscale."""
    img = create_simple_image_array()
    result = preprocess_page(img)

    assert len(result.gray.shape) == 2


def test_preprocess_page_binary_is_binary():
    """Test that binary output contains only 0 and 255."""
    img = create_simple_image_array()
    result = preprocess_page(img)

    unique_values = np.unique(result.binary)
    assert all(v in [0, 255] for v in unique_values)


def test_preprocess_page_angle_in_range():
    """Test that deskew angle is in reasonable range."""
    img = create_simple_image_array()
    result = preprocess_page(img)

    assert -45 <= result.deskew_angle <= 45
