#!/usr/bin/env python
"""Create test fixture images."""

import io
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def create_typed_image():
    """Create a simple image with typed text."""
    img = Image.new("RGB", (400, 300), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((20, 20), "Sample Text Document", fill="black")
    draw.text((20, 60), "This is a test image.", fill="black")
    return img


def create_handwritten_note():
    """Create an image with hand-drawn-like marks."""
    img = Image.new("RGB", (400, 300), color="white")
    draw = ImageDraw.Draw(img)

    draw.line([(20, 50), (100, 80), (150, 40)], fill="black", width=2)
    draw.line([(20, 120), (200, 130)], fill="black", width=2)

    return img


def create_form_with_checkboxes():
    """Create a form with checkboxes."""
    img = Image.new("RGB", (400, 300), color="white")
    draw = ImageDraw.Draw(img)

    draw.text((20, 20), "Survey Form", fill="black")

    draw.rectangle([20, 60, 40, 80], outline="black", width=2)
    draw.text((50, 65), "Option 1", fill="black")

    draw.rectangle([20, 100, 40, 120], outline="black", width=2)
    draw.text((50, 105), "Option 2", fill="black")

    draw.rectangle([20, 140, 40, 160], outline="black", width=2)
    draw.rectangle([24, 144, 36, 156], fill="black")
    draw.text((50, 145), "Option 3 (checked)", fill="black")

    return img


def create_form_with_circles():
    """Create a form with radio buttons (circles)."""
    img = Image.new("RGB", (400, 300), color="white")
    draw = ImageDraw.Draw(img)

    draw.text((20, 20), "Multiple Choice", fill="black")

    draw.ellipse([20, 60, 40, 80], outline="black", width=2)
    draw.text((50, 65), "Choice A", fill="black")

    draw.ellipse([20, 100, 40, 120], outline="black", width=2)
    draw.text((50, 105), "Choice B", fill="black")

    draw.ellipse([20, 140, 40, 160], outline="black", width=2)
    draw.ellipse([26, 146, 34, 154], fill="black")
    draw.text((50, 145), "Choice C (selected)", fill="black")

    return img


def main():
    fixtures_dir = Path(__file__).parent
    images_dir = fixtures_dir / "images"
    images_dir.mkdir(exist_ok=True)

    print("Creating fixture images...")

    img = create_typed_image()
    img.save(images_dir / "typed_clean.png")
    print("✓ typed_clean.png")

    img = create_handwritten_note()
    img.save(images_dir / "handwritten_note.png")
    print("✓ handwritten_note.png")

    img = create_form_with_checkboxes()
    img.save(images_dir / "form_with_checkboxes.png")
    print("✓ form_with_checkboxes.png")

    img = create_form_with_circles()
    img.save(images_dir / "form_with_circles.png")
    print("✓ form_with_circles.png")

    print("\nFixture images created successfully!")


if __name__ == "__main__":
    main()
