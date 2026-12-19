import json
from urllib.parse import parse_qs, urlsplit
from unittest.mock import Mock

import pytest

from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)
from socialflow.modules.instagram.api.instagram_graph_client import (
    InstagramGraphClient,
)
from socialflow.modules.instagram.api.instagram_http_transport import (
    InstagramHttpResponse,
    InstagramHttpTransport,
)
from socialflow.modules.instagram.services.instagram_account_discovery_service import (
    InstagramAccountDiscoveryService,
)


def make_linked_page(
    page_id: str = "123456789",
    instagram_user_id: str = "987654321",
    username: str = "test_instagram",
    access_token: str = "page-secret-token",
) -> dict:
    return {
        "id": page_id,
        "name": "Test Facebook Page",
        "access_token": access_token,
        "instagram_business_account": {
            "id": instagram_user_id,
            "username": username,
        },
    }


def make_service(
    payload: object,
    *,
    limit: int = 25,
    status_code: int = 200,
) -> tuple[InstagramAccountDiscoveryService, Mock]:
    transport = Mock(spec=InstagramHttpTransport)

    transport.get.return_value = InstagramHttpResponse(
        status_code=status_code,
        body=json.dumps(payload).encode("utf-8"),
    )

    client = InstagramGraphClient(
        api_version="v24.0",
        transport=transport,
    )

    return (
        InstagramAccountDiscoveryService(
            client,
            limit=limit,
        ),
        transport,
    )


def test_discovery_returns_instagram_account() -> None:
    service, transport = make_service(
        {"data": [make_linked_page()]}
    )

    accounts = service.discover("user-secret-token")

    assert len(accounts) == 1

    account = accounts[0]

    assert account.instagram_user_id == "987654321"
    assert account.username == "test_instagram"
    assert account.facebook_page_id == "123456789"
    assert account.facebook_page_name == "Test Facebook Page"
    assert account.access_token == "page-secret-token"

    assert "page-secret-token" not in repr(account)

    transport.get.assert_called_once()
    transport.post.assert_not_called()


def test_discovery_uses_correct_graph_request() -> None:
    service, transport = make_service(
        {"data": [make_linked_page()]}
    )

    service.discover("  user-secret-token  ")

    request = transport.get.call_args.kwargs
    parsed_url = urlsplit(request["url"])

    assert parsed_url.scheme == "https"
    assert parsed_url.netloc == "graph.facebook.com"
    assert parsed_url.path == "/v24.0/me/accounts"

    assert parse_qs(parsed_url.query) == {
        "fields": [
            "id,name,access_token,"
            "instagram_business_account{id,username}"
        ],
        "limit": ["25"],
    }

    assert request["headers"]["Authorization"] == (
        "Bearer user-secret-token"
    )

    assert "user-secret-token" not in request["url"]

    transport.get.assert_called_once()
    transport.post.assert_not_called()


def test_discovery_skips_unlinked_facebook_pages() -> None:
    service, transport = make_service(
        {
            "data": [
                {
                    "id": "111",
                    "name": "Unlinked Page",
                    "access_token": "unlinked-secret",
                },
                {
                    "id": "222",
                    "name": "Another Unlinked Page",
                    "instagram_business_account": None,
                },
                make_linked_page(),
            ],
        }
    )

    accounts = service.discover("user-secret-token")

    assert len(accounts) == 1
    assert accounts[0].instagram_user_id == "987654321"

    transport.get.assert_called_once()


def test_discovery_returns_multiple_accounts() -> None:
    service, _ = make_service(
        {
            "data": [
                make_linked_page(),
                make_linked_page(
                    page_id="222",
                    instagram_user_id="333",
                    username="second_account",
                    access_token="second-page-token",
                ),
            ],
        }
    )

    accounts = service.discover("user-secret-token")

    assert [
        account.instagram_user_id
        for account in accounts
    ] == [
        "987654321",
        "333",
    ]

    assert accounts[0].access_token == "page-secret-token"
    assert accounts[1].access_token == "second-page-token"


def test_discovery_returns_empty_list() -> None:
    service, transport = make_service({"data": []})

    assert service.discover("user-secret-token") == []

    transport.get.assert_called_once()
    transport.post.assert_not_called()


def test_discovery_uses_custom_limit() -> None:
    service, transport = make_service(
        {"data": []},
        limit=5,
    )

    service.discover("user-secret-token")

    request = transport.get.call_args.kwargs

    assert parse_qs(
        urlsplit(request["url"]).query
    )["limit"] == ["5"]


@pytest.mark.parametrize(
    "limit",
    [0, -1, 101, True, 1.5, "25", None],
)
def test_discovery_rejects_invalid_limit(limit) -> None:
    with pytest.raises(
        ValueError,
        match="discovery limit",
    ):
        make_service(
            {"data": []},
            limit=limit,
        )


@pytest.mark.parametrize(
    "token",
    [None, "", " ", "\t\n", 123, True, b"token"],
)
def test_discovery_rejects_invalid_user_token(token) -> None:
    service, transport = make_service({"data": []})

    with pytest.raises(ValueError, match="User Access Token"):
        service.discover(token)

    transport.get.assert_not_called()
    transport.post.assert_not_called()


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"data": None},
        {"data": {}},
        {"data": "invalid"},
        {"data": [None]},
        {"data": ["invalid"]},
        {
            "data": [
                {
                    "instagram_business_account": "invalid",
                }
            ],
        },
        {
            "data": [
                {
                    "instagram_business_account": {},
                }
            ],
        },
        {
            "data": [
                make_linked_page(
                    instagram_user_id="invalid",
                ),
            ],
        },
        {
            "data": [
                make_linked_page(
                    instagram_user_id="１２３",
                ),
            ],
        },
        {
            "data": [
                make_linked_page(
                    page_id="invalid",
                ),
            ],
        },
        {
            "data": [
                make_linked_page(username=" "),
            ],
        },
        {
            "data": [
                make_linked_page(access_token=" "),
            ],
        },
    ],
)
def test_discovery_rejects_invalid_response(payload) -> None:
    service, transport = make_service(payload)

    with pytest.raises(InstagramApiError):
        service.discover("user-secret-token")

    transport.get.assert_called_once()
    transport.post.assert_not_called()


def test_discovery_rejects_duplicate_instagram_ids() -> None:
    service, _ = make_service(
        {
            "data": [
                make_linked_page(),
                make_linked_page(page_id="222"),
            ],
        }
    )

    with pytest.raises(InstagramApiError):
        service.discover("user-secret-token")


def test_discovery_rejects_duplicate_page_ids() -> None:
    service, _ = make_service(
        {
            "data": [
                make_linked_page(),
                make_linked_page(instagram_user_id="333"),
            ],
        }
    )

    with pytest.raises(InstagramApiError):
        service.discover("user-secret-token")


def test_discovery_rejects_oversized_response() -> None:
    service, transport = make_service(
        {
            "data": [
                make_linked_page(),
                {
                    "id": "222",
                    "name": "Unlinked Facebook Page",
                },
            ],
        },
        limit=1,
    )

    with pytest.raises(InstagramApiError):
        service.discover("user-secret-token")

    transport.get.assert_called_once()


def test_discovery_does_not_follow_pagination_urls() -> None:
    service, transport = make_service(
        {
            "data": [make_linked_page()],
            "paging": {
                "next": (
                    "https://example.com/next"
                    "?access_token=secret"
                ),
            },
        }
    )

    accounts = service.discover("user-secret-token")

    assert len(accounts) == 1

    transport.get.assert_called_once()
    transport.post.assert_not_called()


@pytest.mark.parametrize("code", [190, 10, 200])
def test_discovery_preserves_api_error_information(
    code: int,
) -> None:
    service, transport = make_service(
        {
            "error": {
                "message": "Sensitive diagnostic user-secret-token",
                "type": "OAuthException",
                "code": code,
            },
        },
        status_code=400,
    )

    with pytest.raises(InstagramApiError) as caught:
        service.discover("user-secret-token")

    assert caught.value.code == code
    assert caught.value.status_code == 400
    assert "user-secret-token" not in str(caught.value)

    transport.get.assert_called_once()
    transport.post.assert_not_called()