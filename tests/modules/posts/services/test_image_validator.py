from pathlib import Path

import pytest
from PIL import Image

from socialflow.modules.posts.services.image_validator import ImageValidator
from socialflow.modules.posts.models.image_attachment import ImageAttachment


def test_image_validator_accepts_readable_image(
    tmp_path: Path,
) -> None:
    path = tmp_path / "valid-image.png"

    image = Image.new("RGB", (100, 100))
    image.save(path)

    attachment = ImageAttachment(path=path)
    validator = ImageValidator()

    validator.validate(attachment)


def test_image_validator_rejects_unreadable_image(
    tmp_path: Path,
) -> None:
    path = tmp_path / "invalid-image.jpg"
    path.write_text("This is not actually an image.")

    attachment = ImageAttachment(path=path)
    validator = ImageValidator()

    with pytest.raises(ValueError, match="Unreadable image file"):
        validator.validate(attachment)

@pytest.mark.parametrize(
    ("extension", "image_format"),
    [
        (".jpg", "JPEG"),
        (".jpeg", "JPEG"),
        (".png", "PNG"),
        (".webp", "WEBP"),
        (".JPG", "JPEG"),
        (".PNG", "PNG"),
        (".WEBP", "WEBP"),
    ],
)
def test_image_validator_accepts_matching_image_format(
    tmp_path: Path,
    extension: str,
    image_format: str,
) -> None:
    path = tmp_path / f"image{extension}"

    with Image.new("RGB", (100, 100)) as image:
        image.save(path, format=image_format)

    ImageValidator.validate(
        ImageAttachment(path=path)
    )


@pytest.mark.parametrize(
    ("extension", "image_format"),
    [
        (".jpg", "PNG"),
        (".jpeg", "WEBP"),
        (".png", "JPEG"),
        (".webp", "PNG"),
        (".jpg", "GIF"),
        (".png", "BMP"),
        (".webp", "TIFF"),
    ],
)
def test_image_validator_rejects_mismatched_image_format(
    tmp_path: Path,
    extension: str,
    image_format: str,
) -> None:
    path = tmp_path / f"image{extension}"

    with Image.new("RGB", (100, 100)) as image:
        image.save(path, format=image_format)

    attachment = ImageAttachment(path=path)

    with pytest.raises(
        ValueError,
        match="Image content does not match its extension",
    ):
        ImageValidator.validate(attachment)


def test_image_validator_rejects_empty_file(
    tmp_path: Path,
) -> None:
    path = tmp_path / "empty.jpg"
    path.touch()

    attachment = ImageAttachment(path=path)

    with pytest.raises(ValueError, match="Unreadable image file"):
        ImageValidator.validate(attachment)


def test_image_validator_rejects_removed_file(
    tmp_path: Path,
) -> None:
    path = tmp_path / "removed.png"

    with Image.new("RGB", (100, 100)) as image:
        image.save(path)

    attachment = ImageAttachment(path=path)
    path.unlink()

    with pytest.raises(ValueError, match="Unreadable image file"):
        ImageValidator.validate(attachment)

@pytest.mark.parametrize(
    "dimensions",
    [
        (15, 10),
        (20, 10),
        (21, 10),
        (30, 30),
    ],
)
def test_image_validator_rejects_decompression_bomb(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    dimensions: tuple[int, int],
) -> None:
    path = tmp_path / "oversized.png"

    with Image.new("RGB", dimensions) as image:
        image.save(path)

    attachment = ImageAttachment(path=path)

    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)

    with pytest.raises(
        ValueError,
        match="Image exceeds the safe pixel limit",
    ):
        ImageValidator.validate(attachment)


def test_image_validator_accepts_image_at_safe_pixel_limit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "safe.png"

    with Image.new("RGB", (10, 10)) as image:
        image.save(path)

    attachment = ImageAttachment(path=path)

    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)

    ImageValidator.validate(attachment)

@pytest.mark.parametrize(
    "removed_bytes",
    [2, 10, 30, 50],
)
def test_image_validator_rejects_truncated_jpeg(
    tmp_path: Path,
    removed_bytes: int,
) -> None:
    path = tmp_path / "truncated.jpg"

    with Image.new("RGB", (100, 100)) as image:
        image.save(path, format="JPEG")

    content = path.read_bytes()
    path.write_bytes(content[:-removed_bytes])

    attachment = ImageAttachment(path=path)

    with pytest.raises(
        ValueError,
        match="Unreadable image file",
    ):
        ImageValidator.validate(attachment)


@pytest.mark.parametrize(
    ("extension", "image_format"),
    [
        (".jpg", "JPEG"),
        (".png", "PNG"),
        (".webp", "WEBP"),
    ],
)
def test_image_validator_accepts_decodable_image(
    tmp_path: Path,
    extension: str,
    image_format: str,
) -> None:
    path = tmp_path / f"valid{extension}"

    with Image.new("RGB", (100, 100)) as image:
        image.save(path, format=image_format)

    ImageValidator.validate(
        ImageAttachment(path=path)
    )
