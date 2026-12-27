from pathlib import Path

import pytest

from socialflow.application.destination_preview_service import (
    build_destination_content_preview,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.components.destination_preview_dialog import (
    DestinationPreviewPanel,
)
from socialflow.modules.posts.models.image_attachment import (
    ImageAttachment,
)
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post


@pytest.mark.parametrize(
    ("title", "text", "expected_warnings"),
    [
        (
            "",
            "Example content.",
            ("WordPress requires a post title.",),
        ),
        (
            "Example title",
            "",
            ("WordPress requires post content.",),
        ),
        (
            " ",
            " ",
            (
                "WordPress requires a post title.",
                "WordPress requires post content.",
            ),
        ),
        (
            "Example title",
            "Example content.",
            (),
        ),
    ],
)
def test_wordpress_preview_validation(
    title: str,
    text: str,
    expected_warnings: tuple[str, ...],
) -> None:
    post = Post(
        text=text,
        title=title,
        language=Language.ENGLISH,
    )

    preview = build_destination_content_preview(
        post,
        PublishingDestination.WORDPRESS,
    )

    assert preview.validation_warnings == expected_warnings


def _create_attachments(
    tmp_path: Path,
    count: int,
) -> tuple[ImageAttachment, ...]:
    attachments: list[ImageAttachment] = []

    for index in range(count):
        path = tmp_path / f"image_{index}.png"
        path.touch()

        attachments.append(
            ImageAttachment(path=path)
        )

    return tuple(attachments)


@pytest.mark.parametrize(
    ("image_count", "expected_warnings"),
    [
        (
            0,
            ("Instagram publishing requires one image.",),
        ),
        (1, ()),
        (
            2,
            (
                "SocialFlow currently supports only "
                "one image per Instagram post.",
            ),
        ),
    ],
)
def test_instagram_preview_image_validation(
    tmp_path: Path,
    image_count: int,
    expected_warnings: tuple[str, ...],
) -> None:
    post = Post(
        text="Example caption.",
        language=Language.ENGLISH,
        images=_create_attachments(
            tmp_path,
            image_count,
        ),
    )

    preview = build_destination_content_preview(
        post,
        PublishingDestination.INSTAGRAM,
    )

    assert preview.validation_warnings == expected_warnings


def test_instagram_preview_preserves_caption_validation() -> None:
    post = Post(
        text="a" * 2201,
        language=Language.ENGLISH,
    )

    preview = build_destination_content_preview(
        post,
        PublishingDestination.INSTAGRAM,
    )

    assert preview.caption_error is not None

    assert preview.validation_warnings == (
        "Instagram publishing requires one image.",
    )


@pytest.mark.parametrize(
    ("text", "image_count", "expected_warnings"),
    [
        (
            "",
            0,
            (
                "Facebook requires text or at least one image.",
            ),
        ),
        ("Example content.", 0, ()),
        ("", 1, ()),
        ("Example content.", 10, ()),
        (
            "Example content.",
            11,
            (
                "SocialFlow supports a maximum of "
                "10 images per Facebook post.",
            ),
        ),
    ],
)
def test_facebook_preview_validation(
    tmp_path: Path,
    text: str,
    image_count: int,
    expected_warnings: tuple[str, ...],
) -> None:
    post = Post(
        text=text,
        language=Language.ENGLISH,
        images=_create_attachments(
            tmp_path,
            image_count,
        ),
    )

    preview = build_destination_content_preview(
        post,
        PublishingDestination.FACEBOOK,
    )

    assert preview.validation_warnings == expected_warnings


@pytest.mark.parametrize(
    ("title", "expected_hidden"),
    [
        ("", False),
        ("Example title", True),
    ],
)
def test_preview_panel_warning_visibility(
    qtbot,
    title: str,
    expected_hidden: bool,
) -> None:
    post = Post(
        title=title,
        text="Example content.",
        language=Language.ENGLISH,
    )

    preview = build_destination_content_preview(
        post,
        PublishingDestination.WORDPRESS,
    )

    panel = DestinationPreviewPanel(preview)
    qtbot.addWidget(panel)

    assert (
        panel.validation_warning_label.isHidden()
        == expected_hidden
    )

    assert panel.validation_warning_label.text() == (
        "\n".join(preview.validation_warnings)
    )