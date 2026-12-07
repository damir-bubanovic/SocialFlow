import pytest

from socialflow.modules.posts.models.remote_media import RemoteMedia
from socialflow.core.destination import (
    PublishingDestination,
)


def test_remote_media_accepts_valid_image():
    media = RemoteMedia(
        remote_id=123,
        destination=PublishingDestination.WORDPRESS,
        source_url="https://example.com/uploads/photo.jpg",
        title="Example photo",
        thumbnail_url="https://example.com/uploads/photo-150x150.jpg",
    )

    assert media.remote_id == 123
    assert media.title == "Example photo"
    assert media.thumbnail_url is not None


def test_remote_media_allows_missing_thumbnail():
    media = RemoteMedia(
        remote_id=123,
        destination=PublishingDestination.WORDPRESS,
        source_url="https://example.com/photo.jpg",
        title="Photo",
    )

    assert media.thumbnail_url is None


@pytest.mark.parametrize(
    "remote_id",
    [0, -1, True, False, "123", 1.5],
)
def test_remote_media_rejects_invalid_id(remote_id):
    with pytest.raises(ValueError, match="positive integer"):
        RemoteMedia(
            remote_id=remote_id,
            destination=PublishingDestination.WORDPRESS,
            source_url="https://example.com/photo.jpg",
            title="Photo",
        )


@pytest.mark.parametrize(
    "source_url",
    [
        "",
        "http://example.com/photo.jpg",
        "not-a-url",
        "https://user:password@example.com/photo.jpg",
    ],
)
def test_remote_media_rejects_invalid_source_url(source_url):
    with pytest.raises(ValueError, match="HTTPS URL"):
        RemoteMedia(
            remote_id=123,
            destination=PublishingDestination.WORDPRESS,
            source_url=source_url,
            title="Photo",
        )


def test_remote_media_rejects_invalid_thumbnail_url():
    with pytest.raises(ValueError, match="HTTPS URL"):
        RemoteMedia(
            remote_id=123,
            destination=PublishingDestination.WORDPRESS,
            source_url="https://example.com/photo.jpg",
            title="Photo",
            thumbnail_url="http://example.com/thumbnail.jpg",
        )

@pytest.mark.parametrize(
    "unsafe_url",
    [
        "https://example.com:invalid/photo.jpg",
        "https://example.com:/photo.jpg",
        "https://example.com:0/photo.jpg",
        "https://example.com:65536/photo.jpg",
        "https://[::1/photo.jpg",
        "https://exam%70le.com/photo.jpg",
        "https://example.com\\photo.jpg",
        "https://example.com/my photo.jpg",
        "https://example.com/photo\n.jpg",
        "https://example.com/photo\r.jpg",
        "https://example.com/photo\t.jpg",
        "https://example.com/photo\x00.jpg",
        "https://example.com/photo\x7f.jpg",
        " https://example.com/photo.jpg",
        "https://example.com/photo.jpg ",
        "https://example.com/photo%.jpg",
        "https://example.com/photo%2.jpg",
        "https://example.com/photo%GG.jpg",
    ],
)
@pytest.mark.parametrize(
    "url_field",
    ["source_url", "thumbnail_url"],
)
def test_remote_media_rejects_unsafe_urls(
    unsafe_url: str,
    url_field: str,
) -> None:
    source_url = "https://example.com/photo.jpg"
    thumbnail_url = "https://example.com/thumbnail.jpg"

    if url_field == "source_url":
        source_url = unsafe_url
        expected_message = "Source URL must be an HTTPS URL."
    else:
        thumbnail_url = unsafe_url
        expected_message = "Thumbnail URL must be an HTTPS URL."

    with pytest.raises(ValueError) as error:
        RemoteMedia(
            remote_id=123,
            destination=PublishingDestination.WORDPRESS,
            source_url=source_url,
            title="Photo",
            thumbnail_url=thumbnail_url,
        )

    assert str(error.value) == expected_message