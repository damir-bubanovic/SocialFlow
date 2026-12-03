from PIL import Image
from pathlib import Path
from typing import cast

import pytest

from socialflow.modules.facebook.services.facebook_image_validator import (
    FacebookImageValidator,
)
from socialflow.modules.posts.models.image_attachment import (
    ImageAttachment,
)


@pytest.mark.parametrize(
    "extension",
    [".jpg", ".jpeg", ".png", ".JPG", ".PNG"],
)
def test_accepts_supported_image_formats(
    tmp_path: Path,
    extension: str,
) -> None:
    path = tmp_path / f"image{extension}"
    path.write_bytes(b"test-image-data")

    attachment = ImageAttachment(path=path)

    assert FacebookImageValidator.validate(attachment) == path


def test_rejects_webp_image(tmp_path: Path) -> None:
    path = tmp_path / "image.webp"
    path.write_bytes(b"test-image-data")

    attachment = ImageAttachment(path=path)

    with pytest.raises(
        ValueError,
        match="supports JPEG and PNG only",
    ):
        FacebookImageValidator.validate(attachment)


def test_rejects_empty_image(tmp_path: Path) -> None:
    path = tmp_path / "empty.jpg"
    path.touch()

    attachment = ImageAttachment(path=path)

    with pytest.raises(
        ValueError,
        match="must not be empty",
    ):
        FacebookImageValidator.validate(attachment)


def test_rejects_deleted_image(tmp_path: Path) -> None:
    path = tmp_path / "deleted.jpg"
    path.write_bytes(b"test-image-data")

    attachment = ImageAttachment(path=path)
    path.unlink()

    with pytest.raises(
        ValueError,
        match="does not exist",
    ):
        FacebookImageValidator.validate(attachment)


@pytest.mark.parametrize(
    ("extension", "image_format"),
    [
        (".jpg", "JPEG"),
        (".jpeg", "JPEG"),
        (".png", "PNG"),
        (".JPG", "JPEG"),
        (".PNG", "PNG"),
    ],
)
def test_accepts_valid_image_content(
    tmp_path: Path,
    extension: str,
    image_format: str,
) -> None:
    path = tmp_path / f"valid{extension}"

    Image.new("RGB", (10, 10)).save(
        path,
        format=image_format,
    )

    attachment = ImageAttachment(path=path)

    assert FacebookImageValidator.validate_content(attachment) == path


@pytest.mark.parametrize(
    "extension",
    [".jpg", ".jpeg", ".png"],
)
def test_rejects_invalid_image_content(
    tmp_path: Path,
    extension: str,
) -> None:
    path = tmp_path / f"invalid{extension}"
    path.write_bytes(b"not-a-real-image")

    attachment = ImageAttachment(path=path)

    with pytest.raises(
        ValueError,
        match="invalid or corrupted image data",
    ):
        FacebookImageValidator.validate_content(attachment)


def test_rejects_mismatched_image_format(tmp_path: Path) -> None:
    path = tmp_path / "incorrect.jpg"

    Image.new("RGB", (10, 10)).save(
        path,
        format="PNG",
    )

    attachment = ImageAttachment(path=path)

    with pytest.raises(
        ValueError,
        match="does not match its extension",
    ):
        FacebookImageValidator.validate_content(attachment)


def test_rejects_truncated_image(tmp_path: Path) -> None:
    path = tmp_path / "truncated.png"

    Image.new("RGB", (10, 10)).save(
        path,
        format="PNG",
    )

    data = path.read_bytes()
    path.write_bytes(data[:20])

    attachment = ImageAttachment(path=path)

    with pytest.raises(
        ValueError,
        match="invalid or corrupted image data",
    ):
        FacebookImageValidator.validate_content(attachment)

@pytest.mark.parametrize(
    "attachment",
    [
        None,
        "",
        "image.jpg",
        Path("image.jpg"),
        123,
        True,
        object(),
    ],
)
@pytest.mark.parametrize(
    "method",
    ["validate", "validate_content"],
)
def test_rejects_invalid_attachment_type(
    attachment: object,
    method: str,
) -> None:
    validator = getattr(FacebookImageValidator, method)

    with pytest.raises(
        TypeError,
        match="Facebook image attachment must be an ImageAttachment",
    ):
        validator(
            cast(ImageAttachment, attachment),
        )

@pytest.mark.parametrize(
    "removed_bytes",
    [2, 10, 30, 50],
)
def test_validate_content_rejects_truncated_jpeg(
    tmp_path: Path,
    removed_bytes: int,
) -> None:
    path = tmp_path / "truncated.jpg"

    with Image.new("RGB", (100, 100), "red") as image:
        image.save(path, format="JPEG")

    image_data = path.read_bytes()
    path.write_bytes(image_data[:-removed_bytes])

    attachment = ImageAttachment(path=path)

    with pytest.raises(
        ValueError,
        match="invalid or corrupted image data",
    ):
        FacebookImageValidator.validate_content(attachment)

@pytest.mark.parametrize(
    "dimensions",
    [
        (15, 10),
        (20, 10),
        (21, 10),
        (30, 30),
    ],
)
def test_validate_content_rejects_excessive_pixel_count(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    dimensions: tuple[int, int],
) -> None:
    path = tmp_path / "oversized.png"

    with Image.new("RGB", dimensions, "red") as image:
        image.save(path, format="PNG")

    attachment = ImageAttachment(path=path)

    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)

    with pytest.raises(
        ValueError,
        match="Facebook image exceeds the safe pixel limit",
    ):
        FacebookImageValidator.validate_content(attachment)


def test_validate_content_accepts_exact_pixel_limit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "valid.png"

    with Image.new("RGB", (10, 10), "red") as image:
        image.save(path, format="PNG")

    attachment = ImageAttachment(path=path)

    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)

    FacebookImageValidator.validate_content(attachment)
