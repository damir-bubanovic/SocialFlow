from unittest.mock import Mock

import pytest

from socialflow.modules.facebook.api.facebook_api_error import (
    FacebookApiError,
)
from socialflow.modules.facebook.auth.facebook_page_access import (
    FacebookPageAccessError,
    require_facebook_page_access,
)


def test_matching_page_is_accepted() -> None:
    client = Mock()
    client.get.return_value = {"id": "123"}

    require_facebook_page_access(
        client,
        page_id=" 123 ",
        access_token="test-token",
    )

    client.get.assert_called_once_with(
        path="me",
        access_token="test-token",
        params={"fields": "id,name"},
    )


@pytest.mark.parametrize(
    "response",
    [
        None,
        [],
        {},
        {"id": 123},
        {"id": "456"},
        {"id": " 123 "},
    ],
)
def test_invalid_identity_is_rejected(response) -> None:
    client = Mock()
    client.get.return_value = response

    with pytest.raises(FacebookPageAccessError):
        require_facebook_page_access(
            client,
            page_id="123",
            access_token="test-token",
        )


@pytest.mark.parametrize(
    ("page_id", "token"),
    [
        ("", "test-token"),
        ("abc", "test-token"),
        ("１２３", "test-token"),
        ("123", None),
        ("123", " "),
    ],
)
def test_invalid_input_never_reaches_api(page_id, token) -> None:
    client = Mock()

    with pytest.raises(FacebookPageAccessError):
        require_facebook_page_access(
            client,
            page_id=page_id,
            access_token=token,
        )

    client.get.assert_not_called()


def test_expired_token_error_is_preserved() -> None:
    client = Mock()
    error = FacebookApiError(
        message="Expired token",
        code=190,
    )
    client.get.side_effect = error

    with pytest.raises(FacebookApiError) as caught:
        require_facebook_page_access(
            client,
            page_id="123",
            access_token="test-token",
        )

    assert caught.value is error