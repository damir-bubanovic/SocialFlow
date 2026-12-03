from io import BytesIO

import pytest
from PIL import Image
from typing import cast

from socialflow.modules.facebook.services.facebook_image_validator import (
    FacebookImageValidator,
)


def make_image_bytes(image_format: str) -> bytes:
    buffer = BytesIO()
    image = Image.new("RGB", (2, 2), color="red")
    image.save(buffer, format=image_format)
    return buffer.getvalue()


@pytest.mark.parametrize(
    ("image_format", "extension"),
    [
        ("JPEG", ".jpg"),
        ("JPEG", ".jpeg"),
        ("PNG", ".png"),
        ("JPEG", ".JPG"),
        ("PNG", ".PNG"),
    ],
)
def test_validate_bytes_accepts_matching_images(
    image_format: str,
    extension: str,
) -> None:
    image_data = make_image_bytes(image_format)

    result = FacebookImageValidator.validate_bytes(
        image_data,
        extension,
    )

    assert result == image_format


@pytest.mark.parametrize(
    ("image_format", "extension"),
    [
        ("JPEG", ".png"),
        ("PNG", ".jpg"),
        ("PNG", ".jpeg"),
    ],
)
def test_validate_bytes_rejects_extension_mismatch(
    image_format: str,
    extension: str,
) -> None:
    image_data = make_image_bytes(image_format)

    with pytest.raises(
        ValueError,
        match="Facebook image content does not match its extension",
    ):
        FacebookImageValidator.validate_bytes(
            image_data,
            extension,
        )


@pytest.mark.parametrize(
    "image_data",
    [
        b"",
        b"not an image",
        b"\\x00\\x01\\x02\\x03",
    ],
)
def test_validate_bytes_rejects_invalid_image_data(
    image_data: bytes,
) -> None:
    with pytest.raises(
        ValueError,
        match="Facebook image contains invalid or corrupted image data",
    ):
        FacebookImageValidator.validate_bytes(
            image_data,
            ".jpg",
        )

@pytest.mark.parametrize(
    "extension",
    [
        "",
        ".webp",
        ".gif",
        ".bmp",
        ".tiff",
        ".svg",
        ".txt",
        "jpg",
        "png",
    ],
)
def test_validate_bytes_rejects_unsupported_extensions(
    extension: str,
) -> None:
    image_data = make_image_bytes("JPEG")

    with pytest.raises(
        ValueError,
        match="Facebook image publishing supports JPEG and PNG only",
    ):
        FacebookImageValidator.validate_bytes(
            image_data,
            extension,
        )

@pytest.mark.parametrize(
    "image_data",
    [
        None,
        "",
        "image data",
        123,
        True,
        [],
        {},
        object(),
        bytearray(b"image data"),
        memoryview(b"image data"),
    ],
)
def test_validate_bytes_rejects_invalid_data_type(
    image_data: object,
) -> None:
    with pytest.raises(
        TypeError,
        match="Facebook image data must be bytes",
    ):
        FacebookImageValidator.validate_bytes(
            cast(bytes, image_data),
            ".jpg",
        )


@pytest.mark.parametrize(
    "extension",
    [
        None,
        123,
        True,
        b".jpg",
        [],
        {},
        object(),
    ],
)
def test_validate_bytes_rejects_invalid_extension_type(
    extension: object,
) -> None:
    image_data = make_image_bytes("JPEG")

    with pytest.raises(
        TypeError,
        match="Facebook image extension must be a string",
    ):
        FacebookImageValidator.validate_bytes(
            image_data,
            cast(str, extension),
        )

@pytest.mark.parametrize(
    "removed_bytes",
    [2, 10, 30, 50],
)
def test_validate_bytes_rejects_truncated_jpeg(
    removed_bytes: int,
) -> None:
    buffer = BytesIO()

    with Image.new("RGB", (100, 100), "red") as image:
        image.save(buffer, format="JPEG")

    image_data = buffer.getvalue()

    with pytest.raises(
        ValueError,
        match="invalid or corrupted image data",
    ):
        FacebookImageValidator.validate_bytes(
            image_data[:-removed_bytes],
            ".jpg",
        )


@pytest.mark.parametrize(
    ("image_format", "extension"),
    [
        ("JPEG", ".jpg"),
        ("JPEG", ".jpeg"),
        ("PNG", ".png"),
    ],
)
def test_validate_bytes_accepts_decodable_image(
    image_format: str,
    extension: str,
) -> None:
    buffer = BytesIO()

    with Image.new("RGB", (100, 100), "red") as image:
        image.save(buffer, format=image_format)

    FacebookImageValidator.validate_bytes(
        buffer.getvalue(),
        extension,
    )

@pytest.mark.parametrize(
    "dimensions",
    [
        (15, 10),
        (20, 10),
        (21, 10),
        (30, 30),
    ],
)
def test_validate_bytes_rejects_excessive_pixel_count(
    monkeypatch: pytest.MonkeyPatch,
    dimensions: tuple[int, int],
) -> None:
    buffer = BytesIO()

    with Image.new("RGB", dimensions, "red") as image:
        image.save(buffer, format="PNG")

    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)

    with pytest.raises(
        ValueError,
        match="Facebook image exceeds the safe pixel limit",
    ):
        FacebookImageValidator.validate_bytes(
            buffer.getvalue(),
            ".png",
        )


def test_validate_bytes_accepts_exact_pixel_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    buffer = BytesIO()

    with Image.new("RGB", (10, 10), "red") as image:
        image.save(buffer, format="PNG")

    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)

    FacebookImageValidator.validate_bytes(
        buffer.getvalue(),
        ".png",
    )
