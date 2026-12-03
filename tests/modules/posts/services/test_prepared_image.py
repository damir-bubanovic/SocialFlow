from pathlib import Path, PurePosixPath
from typing import cast

import pytest

from socialflow.modules.posts.services.prepared_image import PreparedImage
from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.core.destination import PublishingDestination


def test_prepared_image_contains_source_destination_and_path(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.jpg"
    prepared_path = tmp_path / "prepared.jpg"

    source_path.touch()
    prepared_path.touch()

    source = ImageAttachment(
        path=source_path,
    )

    prepared = PreparedImage(
        source=source,
        destination=PublishingDestination.INSTAGRAM,
        path=prepared_path,
    )

    assert prepared.source == source
    assert prepared.destination == PublishingDestination.INSTAGRAM
    assert prepared.path == prepared_path

@pytest.mark.parametrize(
    "invalid_source",
    [None, "source.jpg", Path("source.jpg"), 123, object()],
)
def test_prepared_image_rejects_invalid_source(
    tmp_path: Path,
    invalid_source: object,
) -> None:
    with pytest.raises(TypeError, match="ImageAttachment"):
        PreparedImage(
            source=cast(ImageAttachment, invalid_source),
            destination=PublishingDestination.INSTAGRAM,
            path=tmp_path / "prepared.jpg",
        )


@pytest.mark.parametrize(
    "invalid_destination",
    [None, "instagram", "", 123, True, object()],
)
def test_prepared_image_rejects_invalid_destination(
    tmp_path: Path,
    invalid_destination: object,
) -> None:
    source_path = tmp_path / "source.jpg"
    source_path.touch()

    with pytest.raises(TypeError, match="PublishingDestination"):
        PreparedImage(
            source=ImageAttachment(path=source_path),
            destination=cast(
                PublishingDestination,
                invalid_destination,
            ),
            path=tmp_path / "prepared.jpg",
        )


@pytest.mark.parametrize(
    "invalid_path",
    [
        None,
        "",
        "prepared.jpg",
        b"prepared.jpg",
        123,
        True,
        PurePosixPath("prepared.jpg"),
        object(),
    ],
)
def test_prepared_image_rejects_invalid_path(
    tmp_path: Path,
    invalid_path: object,
) -> None:
    source_path = tmp_path / "source.jpg"
    source_path.touch()

    with pytest.raises(TypeError, match="Path"):
        PreparedImage(
            source=ImageAttachment(path=source_path),
            destination=PublishingDestination.INSTAGRAM,
            path=cast(Path, invalid_path),
        )


def test_prepared_image_accepts_nonexistent_output_path(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.jpg"
    source_path.touch()

    prepared_path = tmp_path / "prepared.jpg"

    prepared = PreparedImage(
        source=ImageAttachment(path=source_path),
        destination=PublishingDestination.INSTAGRAM,
        path=prepared_path,
    )

    assert prepared.path == prepared_path
    assert not prepared.path.exists()
