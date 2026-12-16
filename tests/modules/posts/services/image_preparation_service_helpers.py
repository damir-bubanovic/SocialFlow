"""Shared image preparation service test helpers."""

from PIL import Image
from pathlib import Path


def create_test_image(
    path: Path,
    size: tuple[int, int],
) -> None:
    image = Image.new("RGB", size)
    image.save(path)
