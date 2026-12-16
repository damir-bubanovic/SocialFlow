"""WordPress HTTP post client media tests."""

from email.message import Message
import base64
import json
from io import BytesIO
from unittest.mock import (
    patch,
)
from urllib.error import HTTPError
import pytest
from socialflow.modules.wordpress.api.urllib_wordpress_post_client import (
    UrllibWordPressPostClient,
)
from socialflow.modules.wordpress.models.wordpress_media import (
    WordPressMedia,
)

from tests.modules.wordpress.api.urllib_wordpress_post_client_helpers import (
    make_response,
)


def test_uploads_wordpress_media(tmp_path):
    image_path = tmp_path / "photo.jpg"
    image_data = b"test-image-data"
    image_path.write_bytes(image_data)

    response = make_response()
    response.read.return_value = (
        b'{"id": 123, '
        b'"source_url": "https://example.com/wp-content/uploads/photo.jpg"}'
    )

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient()
        media = client.upload_media(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            image_path=image_path,
        )

    assert isinstance(media, WordPressMedia)
    assert media.media_id == 123
    assert media.source_url == (
        "https://example.com/wp-content/uploads/photo.jpg"
    )

    request = opener.open.call_args.args[0]

    assert request.full_url == (
        "https://example.com/wp-json/wp/v2/media"
    )
    assert request.get_method() == "POST"
    assert request.data == image_data

    assert request.get_header("Content-type") == "image/jpeg"
    assert request.get_header("Content-disposition") == (
        'attachment; filename="photo.jpg"'
    )

    expected_auth = base64.b64encode(
        b"admin:secret"
    ).decode("ascii")

    assert request.get_header("Authorization") == (
        f"Basic {expected_auth}"
    )


@pytest.mark.parametrize(
    "response_body",
    [
        b"{}",
        b'{"id": null}',
        b'{"id": 0}',
        b'{"id": -1}',
        b'{"id": "123"}',
        b'{"id": true}',
    ],
)
def test_upload_media_rejects_invalid_media_id(
    tmp_path,
    response_body,
):
    image_path = tmp_path / "photo.jpg"
    image_path.write_bytes(b"test-image-data")

    response = make_response()
    response.read.return_value = response_body

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        build_opener.return_value.open.return_value = response

        client = UrllibWordPressPostClient()

        with pytest.raises(
            ValueError,
            match="valid media ID",
        ):
            client.upload_media(
                site_url="https://example.com",
                username="admin",
                application_password="secret",
                image_path=image_path,
            )


@pytest.mark.parametrize(
    "status_code",
    [400, 401, 403, 413, 500],
)
def test_upload_media_propagates_http_errors(
    tmp_path,
    status_code,
):
    image_path = tmp_path / "photo.jpg"
    image_path.write_bytes(b"test-image-data")

    error = HTTPError(
        url="https://example.com/wp-json/wp/v2/media",
        code=status_code,
        msg="Media upload failed",
        hdrs=Message(),
        fp=BytesIO(b""),
    )

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        build_opener.return_value.open.side_effect = error

        client = UrllibWordPressPostClient()

        with pytest.raises(HTTPError) as exc_info:
            client.upload_media(
                site_url="https://example.com",
                username="admin",
                application_password="secret",
                image_path=image_path,
            )

    assert exc_info.value.code == status_code


@pytest.mark.parametrize(
    "filename",
    [
        "document.pdf",
        "archive.zip",
        "script.py",
        "photo.bmp",
        "image.svg",
        "file.txt",
    ],
)
def test_upload_media_rejects_unsupported_formats(
    tmp_path,
    filename,
):
    image_path = tmp_path / filename
    image_path.write_bytes(b"test-file-data")

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        client = UrllibWordPressPostClient()

        with pytest.raises(
            ValueError,
            match="Unsupported WordPress image format",
        ):
            client.upload_media(
                site_url="https://example.com",
                username="admin",
                application_password="secret",
                image_path=image_path,
            )

        build_opener.assert_not_called()


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com",
        "https://user:password@example.com",
        "https://example.com?token=secret",
        "https://example.com#fragment",
        "not-a-url",
    ],
)
def test_upload_media_rejects_invalid_urls(
    tmp_path,
    url,
):
    image_path = tmp_path / "photo.jpg"
    image_path.write_bytes(b"test-image-data")

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        client = UrllibWordPressPostClient()

        with pytest.raises(ValueError, match="HTTPS"):
            client.upload_media(
                site_url=url,
                username="admin",
                application_password="secret",
                image_path=image_path,
            )

        build_opener.assert_not_called()


@pytest.mark.parametrize(
    "filename",
    [
        'photo"name.jpg',
        "photo\\name.jpg",
        "photo\nname.jpg",
        "photo\rname.jpg",
    ],
)
def test_upload_media_rejects_unsafe_filenames(
    tmp_path,
    filename,
):
    image_path = tmp_path / filename
    image_path.write_bytes(b"test-image-data")

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        client = UrllibWordPressPostClient()

        with pytest.raises(
            ValueError,
            match="Unsafe image filename",
        ):
            client.upload_media(
                site_url="https://example.com",
                username="admin",
                application_password="secret",
                image_path=image_path,
            )

        build_opener.assert_not_called()


def test_upload_media_returns_media_id_and_source_url(tmp_path):
    image_path = tmp_path / "photo.jpg"
    image_path.write_bytes(b"test-image-data")

    response = make_response()
    response.read.return_value = (
        b'{"id": 123, '
        b'"source_url": "https://example.com/wp-content/uploads/photo.jpg"}'
    )

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        build_opener.return_value.open.return_value = response

        client = UrllibWordPressPostClient()

        media = client.upload_media(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            image_path=image_path,
        )

    assert isinstance(media, WordPressMedia)
    assert media.media_id == 123
    assert media.source_url == (
        "https://example.com/wp-content/uploads/photo.jpg"
    )


def test_deletes_wordpress_media():
    response = make_response()

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient()

        client.delete_media(
            site_url="https://example.com",
            username="admin",
            application_password="test-password",
            media_id=123,
        )

        opener.open.assert_called_once()

        request = opener.open.call_args.args[0]

        assert request.get_method() == "DELETE"

        assert request.full_url == (
            "https://example.com/wp-json/wp/v2/media/"
            "123?force=true"
        )

        assert request.get_header("Accept") == "application/json"

        assert request.get_header("Authorization").startswith("Basic ")

        assert opener.open.call_args.kwargs["timeout"] == 10.0


@pytest.mark.parametrize(
    "media_id",
    [
        0,
        -1,
        True,
        False,
        "123",
        None,
        12.5,
    ],
)
def test_delete_media_rejects_invalid_media_id(media_id):
    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        client = UrllibWordPressPostClient()

        with pytest.raises(
            ValueError,
            match="valid WordPress media ID",
        ):
            client.delete_media(
                site_url="https://example.com",
                username="admin",
                application_password="test-password",
                media_id=media_id,
            )

        build_opener.assert_not_called()


@pytest.mark.parametrize(
    "status_code",
    [400, 401, 403, 404, 500],
)
def test_delete_media_propagates_http_errors(status_code):
    error = HTTPError(
        url="https://example.com/wp-json/wp/v2/media/123?force=true",
        code=status_code,
        msg="Media deletion failed",
        hdrs=Message(),
        fp=BytesIO(b""),
    )

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        build_opener.return_value.open.side_effect = error

        client = UrllibWordPressPostClient()

        with pytest.raises(HTTPError) as exc_info:
            client.delete_media(
                site_url="https://example.com",
                username="admin",
                application_password="test-password",
                media_id=123,
            )

        assert exc_info.value.code == status_code

        build_opener.return_value.open.assert_called_once()


def test_lists_wordpress_image_media():
    media_items = [
        {
            "id": 123,
            "media_type": "image",
            "source_url": "https://example.com/uploads/photo.jpg",
        },
        {
            "id": 456,
            "media_type": "image",
            "source_url": "https://example.com/uploads/banner.png",
        },
    ]

    response = make_response(status=200)
    response.read.return_value = json.dumps(media_items).encode("utf-8")

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient(timeout=5.0)
        result = client.list_media(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            limit=20,
        )

    assert result == media_items

    request = opener.open.call_args.args[0]
    assert request.get_method() == "GET"
    assert request.full_url == (
        "https://example.com/wp-json/wp/v2/media"
        "?per_page=20&orderby=date&order=desc&media_type=image"
    )
    assert opener.open.call_args.kwargs["timeout"] == 5.0

    expected_auth = base64.b64encode(
        b"admin:secret"
    ).decode("ascii")

    assert request.get_header("Authorization") == (
        f"Basic {expected_auth}"
    )


@pytest.mark.parametrize(
    "limit",
    [0, -1, 101, True, False, "20", 1.5],
)
def test_list_media_rejects_invalid_limit(limit):
    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        client = UrllibWordPressPostClient()

        with pytest.raises(ValueError, match="Media limit"):
            client.list_media(
                "https://example.com",
                "admin",
                "secret",
                limit=limit,
            )

        build_opener.assert_not_called()


@pytest.mark.parametrize(
    "site_url",
    [
        "http://example.com",
        "https://user:password@example.com",
        "https://example.com?token=secret",
        "https://example.com#fragment",
        "not-a-url",
    ],
)
def test_list_media_rejects_invalid_url(site_url):
    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        client = UrllibWordPressPostClient()

        with pytest.raises(ValueError, match="HTTPS"):
            client.list_media(
                site_url,
                "admin",
                "secret",
            )

        build_opener.assert_not_called()


@pytest.mark.parametrize(
    "response_body",
    [
        b'{"id": 123}',
        b'[{"id": 123}, null]',
        b'[1, 2, 3]',
    ],
)
def test_list_media_rejects_invalid_response(response_body):
    response = make_response(status=200)
    response.read.return_value = response_body

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        build_opener.return_value.open.return_value = response

        client = UrllibWordPressPostClient()

        with pytest.raises(ValueError, match="Invalid WordPress media"):
            client.list_media(
                "https://example.com",
                "admin",
                "secret",
            )


@pytest.mark.parametrize(
    "source_url",
    [
        "https://",
        "https:///photo.jpg",
        "https://admin:secret@example.com/photo.jpg",
        "https://example.com:invalid/photo.jpg",
        "https://example.com:0/photo.jpg",
        "https://example.com:65536/photo.jpg",
        "https://[::1/photo.jpg",
        "https://exam%70le.com/photo.jpg",
        "https://example.com/photo\n.jpg",
        "https://example.com/photo\x00.jpg",
        "https://example.com\\photo.jpg",
        "https://example.com/photo%GG.jpg",
        "https://example.com/photo.jpg ",
    ],
)
def test_upload_media_rejects_unsafe_source_urls(
    tmp_path,
    source_url: str,
) -> None:
    image_path = tmp_path / "photo.jpg"
    image_path.write_bytes(b"test-image")

    response = make_response()
    response.read.return_value = json.dumps(
        {
            "id": 123,
            "source_url": source_url,
        }
    ).encode("utf-8")

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        build_opener.return_value.open.return_value = response

        with pytest.raises(
            ValueError,
            match="WordPress did not return a valid media URL",
        ):
            UrllibWordPressPostClient().upload_media(
                site_url="https://example.com",
                username="admin",
                application_password="secret",
                image_path=image_path,
            )

        build_opener.return_value.open.assert_called_once()
