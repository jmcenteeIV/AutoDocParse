import io
import pytest
from PIL import Image, ImageDraw


@pytest.fixture
def simple_image_bytes():
    """Create a simple test image with some text-like content."""
    img = Image.new("RGB", (200, 200), color="white")
    draw = ImageDraw.Draw(img)
    draw.rectangle([10, 10, 50, 50], outline="black", width=2)
    draw.ellipse([100, 100, 130, 130], outline="black", width=2)

    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer.getvalue()


def test_parse_sync_simple_image(client, simple_image_bytes):
    """Test sync parse with a simple image."""
    response = client.post(
        "/parse",
        files={"file": ("test.png", io.BytesIO(simple_image_bytes), "image/png")},
    )

    assert response.status_code == 200
    data = response.json()

    assert "source" in data
    assert data["source"]["filename"] == "test.png"
    assert data["source"]["mime_type"] == "image/png"

    assert "pages" in data
    assert len(data["pages"]) == 1

    page = data["pages"][0]
    assert page["page_number"] == 1
    assert page["width"] > 0
    assert page["height"] > 0
    assert "blocks" in page


def test_parse_sync_unsupported_type(client):
    """Test that unsupported file types are rejected."""
    response = client.post(
        "/parse",
        files={"file": ("test.txt", io.BytesIO(b"hello"), "text/plain")},
    )

    assert response.status_code == 415


def test_parse_async_simple_image(client, simple_image_bytes):
    """Test async parse with a simple image."""
    response = client.post(
        "/parse/async",
        files={"file": ("test.png", io.BytesIO(simple_image_bytes), "image/png")},
    )

    assert response.status_code == 202
    data = response.json()

    assert "job_id" in data
    assert "status" in data
