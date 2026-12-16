import json
from dataclasses import dataclass
from unittest.mock import Mock, call

import pytest

from socialflow.core.graph_api_error import GraphApiError
from socialflow.core.graph_api_response_parser import (
    GraphApiResponseParser,
)


@dataclass(frozen=True, slots=True)
class Response:
    status_code: int
    body: bytes


class ExampleGraphApiError(GraphApiError):
    _provider_name = "Example"


def parse(
    status,
    body,
    *,
    error_factory=ExampleGraphApiError,
    optional_int=GraphApiResponseParser.optional_int,
    optional_string=GraphApiResponseParser.optional_string,
):
    return GraphApiResponseParser.parse(
        Response(status, body),
        provider_name="Example",
        error_factory=error_factory,
        optional_int=optional_int,
        optional_string=optional_string,
    )


def encode(payload):
    return json.dumps(payload).encode("utf-8")


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"id": "123"},
        {"data": []},
        {"data": [{"id": "123"}]},
        {"success": True},
        {"error": None},
        {"error": "not an error object"},
        {"error": []},
    ],
)
def test_successful_response_is_preserved(payload):
    assert parse(200, encode(payload)) == payload


@pytest.mark.parametrize(
    "status",
    [
        None,
        True,
        False,
        "200",
        200.0,
        0,
        99,
        600,
        -1,
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_status_is_rejected_first(status):
    with pytest.raises(ExampleGraphApiError) as caught:
        parse(status, None)

    error = caught.value

    assert error.message == (
        "Invalid Example HTTP response status."
    )
    assert error.status_code is None
    assert error.is_transient is False


@pytest.mark.parametrize(
    "body",
    [
        None,
        "{}",
        bytearray(b"{}"),
        memoryview(b"{}"),
        {},
        123,
    ],
)
def test_invalid_body_is_rejected(body):
    with pytest.raises(ExampleGraphApiError) as caught:
        parse(503, body)

    error = caught.value

    assert error.message == (
        "Invalid Example HTTP response body."
    )
    assert error.status_code == 503
    assert error.is_transient is False


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"not-json",
        b"{",
        bytes([255, 254, 255]),
        b"private-response-content",
    ],
)
@pytest.mark.parametrize(
    "status, transient",
    [
        (200, False),
        (400, False),
        (503, True),
    ],
)
def test_invalid_json_preserves_status_and_privacy(
    body,
    status,
    transient,
):
    with pytest.raises(ExampleGraphApiError) as caught:
        parse(status, body)

    error = caught.value

    assert error.message == (
        "Invalid Example API JSON response."
    )
    assert error.status_code == status
    assert error.is_transient is transient
    assert error.__cause__ is None
    assert error.__suppress_context__ is True
    assert "private-response-content" not in str(error)
    assert "private-response-content" not in repr(error)


@pytest.mark.parametrize(
    "payload",
    [
        None,
        True,
        False,
        123,
        1.5,
        "private-payload",
        [],
        [{"id": "123"}],
    ],
)
@pytest.mark.parametrize(
    "status, transient",
    [
        (200, False),
        (503, True),
    ],
)
def test_non_object_json_is_rejected(
    payload,
    status,
    transient,
):
    with pytest.raises(ExampleGraphApiError) as caught:
        parse(status, encode(payload))

    error = caught.value

    assert error.message == (
        "Unexpected Example API response format."
    )
    assert error.status_code == status
    assert error.is_transient is transient
    assert "private-payload" not in str(error)
    assert "private-payload" not in repr(error)


@pytest.mark.parametrize(
    "status, transient",
    [
        (100, False),
        (201, False),
        (204, False),
        (301, False),
        (400, False),
        (401, False),
        (403, False),
        (404, False),
        (408, False),
        (429, True),
        (500, True),
        (501, False),
        (502, True),
        (503, True),
        (504, True),
        (599, False),
    ],
)
def test_non_success_status_without_error_object(
    status,
    transient,
):
    with pytest.raises(ExampleGraphApiError) as caught:
        parse(status, b"{}")

    error = caught.value

    assert error.message == (
        "Unexpected Example HTTP response status."
    )
    assert error.status_code == status
    assert error.is_transient is transient


@pytest.mark.parametrize("status", [200, 400, 503])
def test_structured_error_takes_precedence(status):
    payload = {
        "error": {
            "message": "private-provider-message",
            "type": "private-provider-type",
            "code": 190,
            "error_subcode": 463,
            "is_transient": False,
            "fbtrace_id": "private-trace",
        }
    }

    with pytest.raises(ExampleGraphApiError) as caught:
        parse(status, encode(payload))

    error = caught.value

    assert type(error) is ExampleGraphApiError
    assert error.message == (
        "Example Graph API returned an error."
    )
    assert error.status_code == status
    assert error.code == 190
    assert error.subcode == 463
    assert error.error_type == "private-provider-type"
    assert error.is_transient is (status == 503)

    for representation in (
        error.message,
        str(error),
        repr(error),
    ):
        assert "private-provider-message" not in representation
        assert "private-provider-type" not in representation
        assert "private-trace" not in representation


@pytest.mark.parametrize(
    "code, transient",
    [
        (4, True),
        (17, True),
        (32, True),
        (613, True),
        (1, False),
        (2, False),
        (190, False),
        (200, False),
        (None, False),
        (True, False),
        ("4", False),
        (4.0, False),
    ],
)
def test_graph_code_transient_classification(
    code,
    transient,
):
    with pytest.raises(ExampleGraphApiError) as caught:
        parse(
            400,
            encode({"error": {"code": code}}),
        )

    assert caught.value.is_transient is transient


@pytest.mark.parametrize(
    "flag, transient",
    [
        (True, True),
        (False, False),
        (None, False),
        (1, False),
        (0, False),
        ("true", False),
        ("True", False),
        ([], False),
        ({}, False),
    ],
)
def test_only_literal_true_is_explicitly_transient(
    flag,
    transient,
):
    with pytest.raises(ExampleGraphApiError) as caught:
        parse(
            400,
            encode({
                "error": {"is_transient": flag},
            }),
        )

    assert caught.value.is_transient is transient


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        False,
        "123",
        123.0,
        [],
        {},
    ],
)
def test_invalid_optional_integer_fields_are_ignored(value):
    with pytest.raises(ExampleGraphApiError) as caught:
        parse(
            400,
            encode({
                "error": {
                    "code": value,
                    "error_subcode": value,
                },
            }),
        )

    assert caught.value.code is None
    assert caught.value.subcode is None


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        False,
        123,
        1.5,
        [],
        {},
    ],
)
def test_invalid_optional_string_field_is_ignored(value):
    with pytest.raises(ExampleGraphApiError) as caught:
        parse(
            400,
            encode({"error": {"type": value}}),
        )

    assert caught.value.error_type is None


@pytest.mark.parametrize(
    "value",
    [0, -1, 123, 10**30],
)
def test_optional_integer_preserves_exact_integer(value):
    assert GraphApiResponseParser.optional_int(value) is value


@pytest.mark.parametrize(
    "value",
    ["", " ", "OAuthException", "Unicode-\u010d"],
)
def test_optional_string_preserves_string(value):
    assert GraphApiResponseParser.optional_string(value) is value


def test_optional_helpers_preserve_subclass_rules():
    class IntegerSubclass(int):
        pass

    class StringSubclass(str):
        pass

    assert GraphApiResponseParser.optional_int(
        IntegerSubclass(123)
    ) is None

    value = StringSubclass("Example")

    assert GraphApiResponseParser.optional_string(value) is value


def test_empty_error_object_is_still_an_error():
    with pytest.raises(ExampleGraphApiError) as caught:
        parse(200, b'{"error": {}}')

    assert caught.value.message == (
        "Example Graph API returned an error."
    )
    assert caught.value.status_code == 200
    assert caught.value.code is None
    assert caught.value.subcode is None
    assert caught.value.error_type is None
    assert caught.value.is_transient is False


def test_error_factory_preserves_concrete_exception_type():
    class CustomError(GraphApiError):
        pass

    with pytest.raises(CustomError) as caught:
        parse(400, b"{}", error_factory=CustomError)

    assert type(caught.value) is CustomError
    assert caught.value.message == (
        "Unexpected Example HTTP response status."
    )


def test_injected_optional_helpers_are_used():
    integer_helper = Mock(side_effect=[17, 463])
    string_helper = Mock(return_value="CustomType")

    with pytest.raises(ExampleGraphApiError) as caught:
        parse(
            400,
            encode({
                "error": {
                    "code": "raw-code",
                    "error_subcode": "raw-subcode",
                    "type": "raw-type",
                },
            }),
            optional_int=integer_helper,
            optional_string=string_helper,
        )

    assert integer_helper.call_args_list == [
        call("raw-code"),
        call("raw-subcode"),
    ]
    string_helper.assert_called_once_with("raw-type")

    error = caught.value

    assert error.code == 17
    assert error.subcode == 463
    assert error.error_type == "CustomType"
    assert error.is_transient is True


def test_optional_helpers_not_called_for_success():
    integer_helper = Mock()
    string_helper = Mock()

    assert parse(
        200,
        b'{"id": "123"}',
        optional_int=integer_helper,
        optional_string=string_helper,
    ) == {"id": "123"}

    integer_helper.assert_not_called()
    string_helper.assert_not_called()


def test_optional_helpers_not_called_for_invalid_json():
    integer_helper = Mock()
    string_helper = Mock()

    with pytest.raises(ExampleGraphApiError):
        parse(
            503,
            b"invalid",
            optional_int=integer_helper,
            optional_string=string_helper,
        )

    integer_helper.assert_not_called()
    string_helper.assert_not_called()


def test_injected_helper_failure_propagates():
    failure = RuntimeError("Helper failed")
    integer_helper = Mock(side_effect=failure)
    string_helper = Mock()

    with pytest.raises(RuntimeError) as caught:
        parse(
            400,
            b'{"error": {"code": 190}}',
            optional_int=integer_helper,
            optional_string=string_helper,
        )

    assert caught.value is failure
    integer_helper.assert_called_once_with(190)
    string_helper.assert_not_called()


def test_structural_response_contract():
    class AlternativeResponse:
        @property
        def status_code(self):
            return 200

        @property
        def body(self):
            return b'{"id": "123"}'

    result = GraphApiResponseParser.parse(
        AlternativeResponse(),
        provider_name="Example",
        error_factory=ExampleGraphApiError,
        optional_int=GraphApiResponseParser.optional_int,
        optional_string=GraphApiResponseParser.optional_string,
    )

    assert result == {"id": "123"}


def test_invalid_status_does_not_read_response_body():
    class InvalidResponse:
        status_code = True

        @property
        def body(self):
            pytest.fail("Response body must not be accessed")

    with pytest.raises(ExampleGraphApiError) as caught:
        GraphApiResponseParser.parse(
            InvalidResponse(),
            provider_name="Example",
            error_factory=ExampleGraphApiError,
            optional_int=GraphApiResponseParser.optional_int,
            optional_string=GraphApiResponseParser.optional_string,
        )

    assert caught.value.message == (
        "Invalid Example HTTP response status."
    )


def test_parser_does_not_modify_response():
    body = b'{"data": [{"id": "123"}]}'
    response = Response(200, body)

    arguments = {
        "provider_name": "Example",
        "error_factory": ExampleGraphApiError,
        "optional_int": GraphApiResponseParser.optional_int,
        "optional_string": GraphApiResponseParser.optional_string,
    }

    first = GraphApiResponseParser.parse(
        response,
        **arguments,
    )

    first["data"].clear()

    second = GraphApiResponseParser.parse(
        response,
        **arguments,
    )

    assert response.status_code == 200
    assert response.body is body
    assert second == {"data": [{"id": "123"}]}
