from pathlib import Path, PurePosixPath
from typing import cast

import pytest

from socialflow.modules.posts.models.image_attachment import ImageAttachment


def test_image_attachment_contains_source_path(
    tmp_path: Path,
) -> None:
    path = tmp_path / "socialflow-image.jpg"
    path.touch()

    attachment = ImageAttachment(path=path)

    assert attachment.path == path


def test_image_attachment_rejects_unsupported_format() -> None:
    with pytest.raises(ValueError, match="Unsupported image format"):
        ImageAttachment(path=Path("/tmp/socialflow-image.txt"))


def test_image_attachment_accepts_uppercase_extension(
    tmp_path: Path,
) -> None:
    path = tmp_path / "socialflow-image.JPG"
    path.touch()

    attachment = ImageAttachment(path=path)

    assert attachment.path == path


def test_image_attachment_rejects_missing_file(
    tmp_path: Path,
) -> None:
    path = tmp_path / "missing-image.jpg"

    with pytest.raises(ValueError, match="Image file does not exist"):
        ImageAttachment(path=path)

def test_image_attachment_exposes_filename(
    tmp_path: Path,
) -> None:
    path = tmp_path / "socialflow-image.jpg"
    path.touch()

    attachment = ImageAttachment(path=path)

    assert attachment.filename == "socialflow-image.jpg"

@pytest.mark.parametrize(
    "invalid_path",
    [
        None,
        "",
        "image.jpg",
        b"image.jpg",
        123,
        True,
        PurePosixPath("image.jpg"),
        object(),
    ],
)
def test_image_attachment_rejects_invalid_path_type(
    invalid_path: object,
) -> None:
    with pytest.raises(TypeError, match="Path"):
        ImageAttachment(path=cast(Path, invalid_path))


@pytest.mark.parametrize(
    "extension",
    [".jpg", ".jpeg", ".png", ".webp", ".JPEG", ".PNG", ".WEBP"],
)
def test_image_attachment_accepts_supported_extensions(
    tmp_path: Path,
    extension: str,
) -> None:
    path = tmp_path / f"image{extension}"
    path.touch()

    attachment = ImageAttachment(path=path)

    assert attachment.path == path
    assert attachment.filename == path.name


def test_image_attachment_rejects_directory(
    tmp_path: Path,
) -> None:
    path = tmp_path / "directory.jpg"
    path.mkdir()

    with pytest.raises(ValueError, match="Image file does not exist"):
        ImageAttachment(path=path)


def test_image_attachment_rejects_broken_symlink(
    tmp_path: Path,
) -> None:
    path = tmp_path / "image.jpg"
    path.symlink_to(tmp_path / "missing.jpg")

    with pytest.raises(ValueError, match="Image file does not exist"):
        ImageAttachment(path=path)
