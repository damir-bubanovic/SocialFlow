import pytest

from socialflow.core.graph_api_request_validator import (
    validate_graph_api_request,
)


def validate(
    path="me",
    access_token="test-token",
    params=None,
    missing_token_message="Access token is required.",
):
    return validate_graph_api_request(
        path,
        access_token,
        params,
        missing_token_message=missing_token_message,
    )


@pytest.mark.parametrize(
    "path",
    [
        "me",
        "123456",
        "me/accounts",
        "123456/photos",
        "123456/media",
        "123456/media_publish",
        "node-name",
        "node_name",
        "node.name",
        "node/child/grandchild",
    ],
)
def test_accepts_valid_resource_paths(path):
    assert validate(path=path) is None


@pytest.mark.parametrize(
    "path",
    [
        None,
        123,
        True,
        b"me",
        "",
        "/me",
        "me/",
        "me//accounts",
        ".",
        "..",
        "me/.",
        "me/../accounts",
        "me?fields=id",
        "me#fragment",
        "me\\accounts",
        "https://example.com/me",
        "//example.com/me",
        "me accounts",
        " me",
        "me\n",
        "me\t",
        "me%2Faccounts",
        "%2e%2e",
        "m\u00e9",
        "me:accounts",
        "me@accounts",
    ],
)
def test_rejects_invalid_resource_paths(path):
    with pytest.raises(ValueError) as error:
        validate(path=path)

    assert str(error.value) == (
        "Invalid Graph API resource path."
    )


@pytest.mark.parametrize(
    "token",
    [
        "token",
        " token ",
        "a-b_c.d",
    ],
)
def test_accepts_nonempty_string_tokens(token):
    assert validate(access_token=token) is None


@pytest.mark.parametrize(
    "token",
    [
        None,
        123,
        True,
        b"token",
        "",
        " ",
        "\t",
        "\n",
    ],
)
@pytest.mark.parametrize(
    "provider",
    ["Facebook", "Instagram"],
)
def test_preserves_provider_specific_token_errors(
    token,
    provider,
):
    message = f"{provider} access token is required."

    with pytest.raises(ValueError) as error:
        validate(
            access_token=token,
            missing_token_message=message,
        )

    assert str(error.value) == message


@pytest.mark.parametrize(
    "params",
    [
        None,
        {},
        {"fields": "id,name"},
        {"message": ""},
        {"message": "Hello world"},
        {"message": "Gr\u00fc\u00dfe"},
        {"limit": "10", "fields": "id"},
        {"access_token_hint": "allowed"},
    ],
)
def test_accepts_valid_parameters(params):
    assert validate(params=params) is None


@pytest.mark.parametrize(
    "params",
    [
        [],
        (),
        "fields=id",
        123,
        True,
        b"fields=id",
    ],
)
def test_rejects_non_dictionary_parameters(params):
    with pytest.raises(ValueError) as error:
        validate(params=params)

    assert str(error.value) == (
        "Graph API parameters must be a dictionary."
    )


@pytest.mark.parametrize(
    "params",
    [
        {"": "value"},
        {1: "value"},
        {None: "value"},
        {True: "value"},
        {"limit": 10},
        {"enabled": True},
        {"fields": None},
        {"fields": ["id"]},
        {"fields": {"id": "name"}},
        {"fields": b"id"},
    ],
)
def test_rejects_invalid_parameter_keys_and_values(params):
    with pytest.raises(ValueError) as error:
        validate(params=params)

    assert str(error.value) == (
        "Graph API parameters must contain "
        "non-empty string keys and string values."
    )


@pytest.mark.parametrize(
    "key",
    [
        "access_token",
        "ACCESS_TOKEN",
        "Access_Token",
        "access_TOKEN",
        "aCcEsS_tOkEn",
    ],
)
def test_rejects_access_tokens_in_parameters(key):
    with pytest.raises(ValueError) as error:
        validate(params={key: "private-token"})

    assert str(error.value) == (
        "Access tokens must be sent in the "
        "Authorization header."
    )

    assert "private-token" not in str(error.value)


def test_path_validation_precedes_token_validation():
    with pytest.raises(ValueError) as error:
        validate(
            path="../me",
            access_token=None,
            params=[],
        )

    assert str(error.value) == (
        "Invalid Graph API resource path."
    )


def test_token_validation_precedes_parameter_validation():
    with pytest.raises(ValueError) as error:
        validate(
            access_token="",
            params=[],
        )

    assert str(error.value) == (
        "Access token is required."
    )


def test_parameter_type_validation_precedes_key_validation():
    with pytest.raises(ValueError) as error:
        validate(params=[("access_token", "secret")])

    assert str(error.value) == (
        "Graph API parameters must be a dictionary."
    )


def test_parameter_value_validation_precedes_token_key_check():
    with pytest.raises(ValueError) as error:
        validate(params={"access_token": None})

    assert str(error.value) == (
        "Graph API parameters must contain "
        "non-empty string keys and string values."
    )


def test_does_not_mutate_parameters():
    params = {
        "fields": "id,name",
        "message": "  original value  ",
    }

    original = params.copy()

    validate(params=params)

    assert params == original


def test_validation_error_does_not_expose_credentials():
    secret = "private-credential-value"

    with pytest.raises(ValueError) as error:
        validate(
            path="../me",
            access_token=secret,
        )

    assert secret not in str(error.value)
    assert secret not in repr(error.value)


def test_preserves_dictionary_subclass_support():
    class Parameters(dict):
        pass

    params = Parameters(fields="id")

    assert validate(params=params) is None
