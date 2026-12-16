"""WordPress HTTP post client metadata tests."""

import json
from unittest.mock import (
    patch,
)
from typing import cast
import pytest
from socialflow.modules.wordpress.api.urllib_wordpress_post_client import (
    UrllibWordPressPostClient,
)

from tests.modules.wordpress.api.urllib_wordpress_post_client_helpers import (
    make_response,
)


def test_create_post_includes_wordpress_tag_ids():
    response = make_response(status=201)

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient()

        status = client.create_post(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            content="Hello WordPress",
            tags=(12, 34),
            title="WordPress Test Title",
        )

    assert status == 201

    request = opener.open.call_args.args[0]
    payload = json.loads(request.data.decode("utf-8"))

    assert payload == {
        "title": "WordPress Test Title",
        "content": "Hello WordPress",
        "status": "publish",
        "tags": [12, 34],
    }


@pytest.mark.parametrize(
    "tags",
    [
        (0,),
        (-1,),
        (True,),
        ("12",),
        (12.5,),
        (None,),
    ],
)
def test_create_post_rejects_invalid_tag_ids(tags):
    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        client = UrllibWordPressPostClient()

        with pytest.raises(
            ValueError,
            match="WordPress tag IDs must be positive integers",
        ):
            client.create_post(
                site_url="https://example.com",
                username="admin",
                application_password="secret",
                content="Hello WordPress",
                tags=cast(tuple[int, ...], tags),
            )

        build_opener.assert_not_called()


def test_update_post_includes_wordpress_tag_ids():
    response = make_response(status=200)

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient()

        status = client.update_post(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            post_id=123,
            content="Updated content",
            tags=(12, 34),
        )

    assert status == 200

    request = opener.open.call_args.args[0]

    assert request.full_url == (
        "https://example.com/wp-json/wp/v2/posts/123"
    )
    assert request.get_method() == "POST"

    payload = json.loads(request.data.decode("utf-8"))

    assert payload == {
        "content": "Updated content",
        "tags": [12, 34],
    }


def test_update_post_can_remove_all_tags():
    response = make_response(status=200)

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient()

        status = client.update_post(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            post_id=123,
            content="Updated content",
            tags=(),
        )

    assert status == 200

    request = opener.open.call_args.args[0]
    payload = json.loads(request.data.decode("utf-8"))

    assert payload == {
        "content": "Updated content",
        "tags": [],
    }


@pytest.mark.parametrize(
    "tags",
    [
        (0,),
        (-1,),
        (True,),
        ("12",),
        (12.5,),
        (None,),
        [12],
    ],
)
def test_update_post_rejects_invalid_tag_ids(tags):
    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        client = UrllibWordPressPostClient()

        with pytest.raises(
            ValueError,
            match="WordPress tag IDs must be positive integers",
        ):
            client.update_post(
                site_url="https://example.com",
                username="admin",
                application_password="secret",
                post_id=123,
                content="Updated content",
                tags=cast(tuple[int, ...], tags),
            )

        build_opener.assert_not_called()


def test_update_post_assigns_featured_image():
    response = make_response(status=200)

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient()

        status = client.update_post(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            post_id=123,
            content="Updated content",
            featured_media_id=456,
        )

    assert status == 200

    request = opener.open.call_args.args[0]
    payload = json.loads(request.data.decode("utf-8"))

    assert request.full_url == (
        "https://example.com/wp-json/wp/v2/posts/123"
    )
    assert request.get_method() == "POST"

    assert payload == {
        "content": "Updated content",
        "featured_media": 456,
    }


def test_update_post_removes_featured_image():
    response = make_response(status=200)

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient()

        status = client.update_post(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            post_id=123,
            content="Updated content",
            featured_media_id=0,
        )

    assert status == 200

    request = opener.open.call_args.args[0]
    payload = json.loads(request.data.decode("utf-8"))

    assert payload == {
        "content": "Updated content",
        "featured_media": 0,
    }


def test_update_post_preserves_featured_image_when_omitted():
    response = make_response(status=200)

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient()

        status = client.update_post(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            post_id=123,
            content="Updated content",
        )

    assert status == 200

    request = opener.open.call_args.args[0]
    payload = json.loads(request.data.decode("utf-8"))

    assert payload == {
        "content": "Updated content",
    }
    assert "featured_media" not in payload


def test_update_post_combines_tags_and_featured_image():
    response = make_response(status=200)

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient()

        status = client.update_post(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            post_id=123,
            content="Updated content",
            tags=(12, 34),
            featured_media_id=456,
        )

    assert status == 200

    request = opener.open.call_args.args[0]
    payload = json.loads(request.data.decode("utf-8"))

    assert payload == {
        "content": "Updated content",
        "tags": [12, 34],
        "featured_media": 456,
    }


@pytest.mark.parametrize(
    "featured_media_id",
    [
        -1,
        True,
        False,
        "123",
        12.5,
    ],
)
def test_update_post_rejects_invalid_featured_media_id(
    featured_media_id,
):
    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        client = UrllibWordPressPostClient()

        with pytest.raises(
            ValueError,
            match="WordPress featured media ID",
        ):
            client.update_post(
                site_url="https://example.com",
                username="admin",
                application_password="secret",
                post_id=123,
                content="Updated content",
                featured_media_id=featured_media_id,
            )

        build_opener.assert_not_called()


@pytest.mark.parametrize(
    "post_status",
    ("draft", "pending", "private", "publish"),
)
def test_update_post_includes_wordpress_status(post_status):
    response = make_response(status=200)

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient()

        result = client.update_post(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            post_id=123,
            content="Updated content",
            status=post_status,
        )

    assert result == 200

    request = opener.open.call_args.args[0]

    assert request.full_url == (
        "https://example.com/wp-json/wp/v2/posts/123"
    )
    assert request.get_method() == "POST"

    payload = json.loads(request.data.decode("utf-8"))

    assert payload == {
        "content": "Updated content",
        "status": post_status,
    }


@pytest.mark.parametrize(
    "post_status",
    ("", "scheduled", "trash", "PUBLISH", 123, True),
)
def test_update_post_rejects_invalid_wordpress_status(post_status):
    client = UrllibWordPressPostClient()

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        with pytest.raises(
            ValueError,
            match="Unsupported WordPress post status",
        ):
            client.update_post(
                site_url="https://example.com",
                username="admin",
                application_password="secret",
                post_id=123,
                content="Updated content",
                status=cast(str, post_status),
            )

    build_opener.assert_not_called()


def test_update_post_combines_status_tags_and_featured_image():
    response = make_response(status=200)

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient()

        result = client.update_post(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            post_id=123,
            content="Updated content",
            tags=(10, 20),
            featured_media_id=456,
            status="draft",
        )

    assert result == 200

    request = opener.open.call_args.args[0]
    payload = json.loads(request.data.decode("utf-8"))

    assert payload == {
        "content": "Updated content",
        "tags": [10, 20],
        "featured_media": 456,
        "status": "draft",
    }


@pytest.mark.parametrize(
    "title",
    ["Updated title", "Novi naslov čćžšđ"],
)
def test_update_post_includes_wordpress_title(title):
    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        response = build_opener.return_value.open.return_value
        response.__enter__.return_value.status = 200

        client = UrllibWordPressPostClient()

        result = client.update_post(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            post_id=123,
            content="Updated content",
            title=title,
        )

        assert result == 200

        request = build_opener.return_value.open.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))

        assert payload == {
            "content": "Updated content",
            "title": title,
        }


@pytest.mark.parametrize(
    "title",
    ["", "   ", 123, True, []],
)
def test_update_post_rejects_invalid_wordpress_title(title):
    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        client = UrllibWordPressPostClient()

        with pytest.raises(
            ValueError,
            match="WordPress post title",
        ):
            client.update_post(
                site_url="https://example.com",
                username="admin",
                application_password="secret",
                post_id=123,
                content="Updated content",
                title=title,
            )

        build_opener.assert_not_called()


def test_create_post_includes_selected_categories_in_payload():
    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        build_opener.return_value.open.return_value = make_response()

        client = UrllibWordPressPostClient()
        client.create_post(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            content="Hello WordPress",
            title="Category Test",
            categories=(10, 20),
        )

    request = build_opener.return_value.open.call_args.args[0]
    payload = json.loads(request.data.decode("utf-8"))

    assert payload["categories"] == [10, 20]


def test_create_post_omits_categories_when_none_selected():
    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        build_opener.return_value.open.return_value = make_response()

        client = UrllibWordPressPostClient()
        client.create_post(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            content="Hello WordPress",
            title="Category Test",
        )

    request = build_opener.return_value.open.call_args.args[0]
    payload = json.loads(request.data.decode("utf-8"))

    assert "categories" not in payload


@pytest.mark.parametrize(
    "categories",
    [
        (0,),
        (-1,),
        ("10",),
        (True,),
        (1.5,),
    ],
)
def test_create_post_rejects_invalid_category_ids(categories):
    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        client = UrllibWordPressPostClient()

        with pytest.raises(
            ValueError,
            match="WordPress category IDs must be positive integers",
        ):
            client.create_post(
                site_url="https://example.com",
                username="admin",
                application_password="secret",
                content="Hello WordPress",
                title="Category Test",
                categories=cast(tuple[int, ...], categories),
            )

        build_opener.assert_not_called()


def test_update_post_includes_selected_categories():
    response = make_response(status=200)

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient()
        status = client.update_post(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            post_id=123,
            content="Updated content",
            categories=(10, 20),
        )

    assert status == 200

    request = opener.open.call_args.args[0]
    payload = json.loads(request.data.decode("utf-8"))

    assert payload == {
        "content": "Updated content",
        "categories": [10, 20],
    }


def test_update_post_can_remove_all_categories():
    response = make_response(status=200)

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient()
        status = client.update_post(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            post_id=123,
            content="Updated content",
            categories=(),
        )

    assert status == 200

    request = opener.open.call_args.args[0]
    payload = json.loads(request.data.decode("utf-8"))

    assert payload == {
        "content": "Updated content",
        "categories": [],
    }


def test_update_post_preserves_categories_when_omitted():
    response = make_response(status=200)

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient()
        status = client.update_post(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            post_id=123,
            content="Updated content",
        )

    assert status == 200

    request = opener.open.call_args.args[0]
    payload = json.loads(request.data.decode("utf-8"))

    assert payload == {
        "content": "Updated content",
    }


@pytest.mark.parametrize(
    "categories",
    [
        (0,),
        (-1,),
        (True,),
        ("10",),
        (10.5,),
        (None,),
        [10],
        "10",
    ],
)
def test_update_post_rejects_invalid_categories(categories):
    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        client = UrllibWordPressPostClient()

        with pytest.raises(
            ValueError,
            match="WordPress category IDs must be positive integers",
        ):
            client.update_post(
                site_url="https://example.com",
                username="admin",
                application_password="secret",
                post_id=123,
                content="Updated content",
                categories=cast(tuple[int, ...], categories),
            )

        build_opener.assert_not_called()
