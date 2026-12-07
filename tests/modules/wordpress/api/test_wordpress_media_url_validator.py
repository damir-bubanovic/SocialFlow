import pytest

from socialflow.modules.wordpress.api.wordpress_media_url_validator import (
    validate_wordpress_media_url,
)


@pytest.mark.parametrize(
    "source_url",
    [
        "https://example.com/photo.jpg",
        "https://example.com/wp-content/uploads/photo.jpg",
        "https://cdn.example.com/photo.jpg",
        "https://cdn.example.com/photo.jpg?width=1200&height=630",
        "https://cdn.example.com/photo.jpg?token=abc%2F123",
        "https://example.com/photo.jpg#preview",
        "https://example.com/my%20photo.jpg",
        "https://example.com/photo%25.jpg",
        "https://example.com:443/photo.jpg",
        "https://example.com:8443/photo.jpg",
        "https://example.com:65535/photo.jpg",
        "https://192.168.1.10/photo.jpg",
        "https://[::1]/photo.jpg",
        "HTTPS://example.com/photo.jpg",
        "https://example.com/wp-json/media/photo.jpg",
    ],
)
def test_accepts_valid_media_urls(source_url: str) -> None:
    assert validate_wordpress_media_url(source_url) is None


@pytest.mark.parametrize(
    "source_url",
    [
        None,
        True,
        123,
        b"https://example.com/photo.jpg",
        "",
        "not-a-url",
        "http://example.com/photo.jpg",
        "ftp://example.com/photo.jpg",
        "https://",
        "https:///photo.jpg",
        "https://user@example.com/photo.jpg",
        "https://user:secret@example.com/photo.jpg",
        "https://example.com:/photo.jpg",
        "https://example.com:invalid/photo.jpg",
        "https://example.com:-1/photo.jpg",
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
        "https://example.com/photo.jpg?token=%GG",
    ],
)
def test_rejects_invalid_media_urls(source_url) -> None:
    with pytest.raises(
        ValueError,
        match="WordPress did not return a valid media URL",
    ):
        validate_wordpress_media_url(source_url)


def test_media_url_validation_does_not_expose_credentials() -> None:
    source_url = (
        "https://admin:sensitive-password@example.com/photo.jpg"
        "?token=sensitive-token"
    )

    with pytest.raises(ValueError) as error:
        validate_wordpress_media_url(source_url)

    assert str(error.value) == (
        "WordPress did not return a valid media URL."
    )
    assert "sensitive-password" not in repr(error.value)
    assert "sensitive-token" not in repr(error.value)