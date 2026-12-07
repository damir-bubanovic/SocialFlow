import pytest

from socialflow.modules.wordpress.api.wordpress_site_url_validator import (
    validate_wordpress_site_url,
)


@pytest.mark.parametrize(
    "site_url",
    [
        "https://example.com",
        "https://example.com/",
        "https://example.com/blog",
        "https://example.com/blog/",
        "https://example.com/sites/blog",
        "https://example.com:443",
        "https://example.com:8443/blog",
        "https://example.com:65535",
        "https://192.168.1.10:8443/blog",
        "https://[::1]:8443/blog",
        "https://wordpress.local",
        "HTTPS://example.com/blog",
        "https://example.com/my%20blog",
        "https://example.com/my-wp-json-site",
        "https://example.com/version..2",
    ],
)
def test_accepts_valid_site_urls(site_url: str) -> None:
    assert validate_wordpress_site_url(site_url) is None


@pytest.mark.parametrize(
    "site_url",
    [
        None,
        True,
        123,
        b"https://example.com",
        "",
        "not-a-url",
        "http://example.com",
        "ftp://example.com",
        "https://",
        "https:///blog",
        "https://admin@example.com",
        "https://admin:secret@example.com",
        "https://example.com?token=secret",
        "https://example.com#fragment",
        "https://example.com?",
        "https://example.com#",
        "https://example.com:",
        "https://example.com:invalid",
        "https://example.com:-1",
        "https://example.com:0",
        "https://example.com:65536",
        "https://[::1",
        "https://example.com/wp-json",
        "https://example.com/wp-json/",
        "https://example.com/blog/wp-json/wp/v2/posts",
        "https://example.com/WP-JSON",
        "https://example.com/%77p-json",
        "https://example.com/path/../other",
        "https://example.com/path/./other",
        "https://example.com/path/%2e%2e/other",
        "https://example.com/path/%2E/other",
        "https://example.com/path%2f..%2fother",
        " https://example.com",
        "https://example.com ",
        "https://exam ple.com",
        "https://exam\tple.com",
        "https://example.com/\nblog",
        "https://example.com/\rblog",
        "https://example.com/\x00blog",
        "https://example.com/\x7fblog",
        "https://example.com\\blog",
        "https://example.com/%5cblog",
        "https://example.com/%00blog",
        "https://example.com/%0ablog",
        "https://example.com/%7fblog",
    ],
)
def test_rejects_invalid_site_urls(site_url) -> None:
    with pytest.raises(ValueError, match="HTTPS"):
        validate_wordpress_site_url(site_url)


def test_validation_error_does_not_expose_credentials() -> None:
    secret = "sensitive-test-password"

    with pytest.raises(ValueError) as error:
        validate_wordpress_site_url(
            f"https://admin:{secret}@example.com"
        )

    assert str(error.value) == (
        "A valid HTTPS WordPress URL is required."
    )
    assert secret not in repr(error.value)

@pytest.mark.parametrize(
    "site_url",
    [
        "https://example.com/path/%252e%252e/other",
        "https://example.com/path/%25252e%25252e/other",
        "https://example.com/%2577p-json",
        "https://example.com/path/%252f..%252fother",
        "https://example.com/%255cblog",
        "https://example.com/%2500blog",
        "https://example.com/%250ablog",
        "https://example.com/%257fblog",
        "https://exam%70le.com",
        "https://example.com%00",
        "https://example.com%2fother",
        "https://[::1]invalid",
        "https://[::1]invalid:443",
        "https://example.com/blog%",
        "https://example.com/blog%2",
        "https://example.com/blog%GG",
    ],
)
def test_rejects_ambiguous_site_urls(site_url: str) -> None:
    with pytest.raises(ValueError, match="HTTPS"):
        validate_wordpress_site_url(site_url)