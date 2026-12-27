from pathlib import Path

import pytest
from PIL import Image

from socialflow.modules.posts.components.image_thumbnail import (
    load_image_thumbnail,
)


@pytest.mark.parametrize(
    ("source_size", "expected_size"),
    [
        ((800, 400), (120, 60)),
        ((400, 800), (60, 120)),
        ((800, 800), (120, 120)),
        ((40, 20), (40, 20)),
    ],
)
def test_thumbnail_preserves_aspect_ratio(
    qapp,
    tmp_path: Path,
    source_size: tuple[int, int],
    expected_size: tuple[int, int],
) -> None:
    assert qapp is not None

    path = tmp_path / "image.png"

    Image.new(
        "RGB",
        source_size,
        color="blue",
    ).save(path)

    pixmap = load_image_thumbnail(path)

    assert not pixmap.isNull()

    assert (
        pixmap.width(),
        pixmap.height(),
    ) == expected_size


def test_thumbnail_supports_custom_dimensions(
    qapp,
    tmp_path: Path,
) -> None:
    assert qapp is not None

    path = tmp_path / "image.png"

    Image.new(
        "RGB",
        (800, 400),
        color="blue",
    ).save(path)

    pixmap = load_image_thumbnail(
        path,
        maximum_dimension=240,
    )

    assert not pixmap.isNull()
    assert pixmap.width() == 240
    assert pixmap.height() == 120


def test_thumbnail_handles_missing_image(
    qapp,
    tmp_path: Path,
) -> None:
    assert qapp is not None

    pixmap = load_image_thumbnail(
        tmp_path / "missing.png"
    )

    assert pixmap.isNull()


def test_thumbnail_handles_invalid_image(
    qapp,
    tmp_path: Path,
) -> None:
    assert qapp is not None

    path = tmp_path / "invalid.png"
    path.write_bytes(b"Invalid image content")

    pixmap = load_image_thumbnail(path)

    assert pixmap.isNull()


def test_thumbnail_rejects_excessive_pixel_count(
    qapp,
    tmp_path: Path,
    monkeypatch,
) -> None:
    assert qapp is not None

    path = tmp_path / "image.png"

    Image.new(
        "RGB",
        (100, 100),
        color="blue",
    ).save(path)

    monkeypatch.setattr(
        Image,
        "MAX_IMAGE_PIXELS",
        1000,
    )

    pixmap = load_image_thumbnail(path)

    assert pixmap.isNull()


@pytest.mark.parametrize(
    "maximum_dimension",
    [0, -1],
)
def test_thumbnail_rejects_invalid_dimensions(
    tmp_path: Path,
    maximum_dimension: int,
) -> None:
    with pytest.raises(
        ValueError,
        match="Thumbnail dimensions must be positive",
    ):
        load_image_thumbnail(
            tmp_path / "image.png",
            maximum_dimension=maximum_dimension,
        )