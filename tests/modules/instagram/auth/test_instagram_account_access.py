from unittest.mock import Mock

import pytest

from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)
from socialflow.modules.instagram.auth.instagram_account_access import (
    InstagramAccountAccessError,
    require_instagram_account_access,
)


def test_matching_instagram_account_is_accepted() -> None:
    client = Mock()
    client.get.return_value = {
        "id": "123",
        "username": "example_user",
    }

    require_instagram_account_access(
        client,
        instagram_user_id=" 123 ",
        access_token=" test-token ",
    )

    client.get.assert_called_once_with(
        path="123",
        access_token="test-token",
        params={"fields": "id,username"},
    )


@pytest.mark.parametrize(
    "response",
    [
        None,
        [],
        {},
        {"id": None},
        {"id": 123},
        {"id": "456"},
        {"id": " 123 "},
    ],
)
def test_invalid_identity_is_rejected(response) -> None:
    client = Mock()
    client.get.return_value = response

    with pytest.raises(InstagramAccountAccessError):
        require_instagram_account_access(
            client,
            instagram_user_id="123",
            access_token="test-token",
        )


@pytest.mark.parametrize(
    ("instagram_user_id", "token"),
    [
        ("", "test-token"),
        ("me", "test-token"),
        ("abc", "test-token"),
        ("１２３", "test-token"),
        ("123/456", "test-token"),
        (123, "test-token"),
        ("123", None),
        ("123", ""),
        ("123", " "),
    ],
)
def test_invalid_input_never_reaches_api(
    instagram_user_id,
    token,
) -> None:
    client = Mock()

    with pytest.raises(InstagramAccountAccessError):
        require_instagram_account_access(
            client,
            instagram_user_id=instagram_user_id,
            access_token=token,
        )

    client.get.assert_not_called()


@pytest.mark.parametrize(
    ("status_code", "code", "is_transient"),
    [
        (400, 190, False),
        (403, 200, False),
        (403, 10, False),
        (503, None, True),
    ],
)
def test_api_error_is_preserved(
    status_code,
    code,
    is_transient,
) -> None:
    client = Mock()

    error = InstagramApiError(
        message="Sensitive API details",
        status_code=status_code,
        code=code,
        is_transient=is_transient,
    )

    client.get.side_effect = error

    with pytest.raises(InstagramApiError) as caught:
        require_instagram_account_access(
            client,
            instagram_user_id="123",
            access_token="test-token",
        )

    assert caught.value is error