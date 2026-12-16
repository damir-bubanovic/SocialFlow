"""Shared image test helpers."""

from pathlib import Path
from PIL import Image


def create_test_image(
    path: Path,
    size: tuple[int, int],
) -> None:
    image = Image.new("RGB", size)
    image.save(path)
