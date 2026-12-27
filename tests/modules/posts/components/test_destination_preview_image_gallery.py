from pathlib import Path

import pytest
from PIL import Image

from socialflow.application.destination_preview_service import (
    build_destination_content_preview,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.components.destination_preview_dialog import (
    DestinationPreviewPanel,
)
from socialflow.modules.posts.components.destination_preview_image_gallery import (
    DestinationPreviewImageGallery,
)
from socialflow.modules.posts.models.image_attachment import (
    ImageAttachment,
)
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post


def _create_image(
    path: Path,
    size: tuple[int, int] = (800, 400),
) -> ImageAttachment:
    Image.new(
        "RGB",
        size,
        color="blue",
    ).save(path)

    return ImageAttachment(path=path)


def test_empty_gallery_is_hidden(qtbot) -> None:
    gallery = DestinationPreviewImageGallery(())
    qtbot.addWidget(gallery)

    assert gallery.isHidden()
    assert not gallery.thumbnail_labels


def test_gallery_displays_selected_images(
    qtbot,
    tmp_path: Path,
) -> None:
    images = (
        _create_image(
            tmp_path / "landscape.png",
            (800, 400),
        ),
        _create_image(
            tmp_path / "portrait.png",
            (400, 800),
        ),
    )

    gallery = DestinationPreviewImageGallery(images)
    qtbot.addWidget(gallery)

    assert not gallery.isHidden()

    assert gallery.heading_label.text() == (
        "Selected images (2)"
    )

    assert len(gallery.thumbnail_labels) == 2

    first = gallery.thumbnail_labels[0].pixmap()
    second = gallery.thumbnail_labels[1].pixmap()

    assert first is not None
    assert second is not None

    assert not first.isNull()
    assert not second.isNull()

    assert (first.width(), first.height()) == (
        140, 70
    )

    assert (second.width(), second.height()) == (
        70, 140
    )


def test_gallery_handles_unreadable_image(
    qtbot,
    tmp_path: Path,
) -> None:
    path = tmp_path / "invalid.png"
    path.write_bytes(b"Invalid image content")

    gallery = DestinationPreviewImageGallery(
        (ImageAttachment(path=path),)
    )

    qtbot.addWidget(gallery)

    assert gallery.thumbnail_labels[0].text() == (
        "Preview unavailable."
    )


def test_gallery_handles_deleted_image(
    qtbot,
    tmp_path: Path,
) -> None:
    path = tmp_path / "image.png"

    attachment = _create_image(path)

    path.unlink()

    gallery = DestinationPreviewImageGallery(
        (attachment,)
    )

    qtbot.addWidget(gallery)

    assert gallery.thumbnail_labels[0].text() == (
        "Preview unavailable."
    )


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_destination_preview_includes_images(
    qtbot,
    tmp_path: Path,
    destination: PublishingDestination,
) -> None:
    attachment = _create_image(
        tmp_path / "image.png"
    )

    post = Post(
        text="Example content.",
        title="Example title",
        language=Language.ENGLISH,
        images=(attachment,),
    )

    preview = build_destination_content_preview(
        post,
        destination,
    )

    assert preview.images == (attachment,)

    panel = DestinationPreviewPanel(preview)
    qtbot.addWidget(panel)

    assert not panel.image_gallery.isHidden()

    assert len(
        panel.image_gallery.thumbnail_labels
    ) == 1

    pixmap = (
        panel.image_gallery
        .thumbnail_labels[0]
        .pixmap()
    )

    assert pixmap is not None
    assert not pixmap.isNull()