from dataclasses import dataclass
from io import BytesIO
from unittest.mock import Mock
from urllib.error import HTTPError, URLError

import pytest

from socialflow.core.https_request_executor import (
    HttpsRequestExecutor,
)


@dataclass(frozen=True, slots=True)
class RawResponse:
    status_code: int
    body: bytes


@pytest.fixture
def transport_context():
    response = Mock()
    response.status = 200
    response.read.return_value = b'{"ok": true}'

    context_manager = Mock()
    context_manager.__enter__ = Mock(return_value=response)
    context_manager.__exit__ = Mock(return_value=False)

    opener = Mock()
    opener.open.return_value = context_manager

    opener_factory = Mock(return_value=opener)
    response_factory = Mock(side_effect=RawResponse)

    return (
        opener,
        opener_factory,
        response_factory,
        response,
        context_manager,
    )


def execute(context, **overrides):
    _, opener_factory, response_factory, _, _ = context

    arguments = {
        "url": "https://example.com/resource",
        "headers": {"Authorization": "Bearer test-token"},
        "timeout": 10.0,
        "method": "GET",
        "body": None,
        "opener_factory": opener_factory,
        "response_factory": response_factory,
    }

    arguments.update(overrides)

    return HttpsRequestExecutor.execute(**arguments)


@pytest.mark.parametrize(
    ("method", "body"),
    [
        ("GET", None),
        ("POST", b"payload"),
        ("POST", b""),
        ("DELETE", None),
    ],
)
def test_executes_request_with_original_arguments(
    transport_context,
    method,
    body,
):
    opener, factory, response_factory, response, manager = (
        transport_context
    )

    result = execute(
        transport_context,
        method=method,
        body=body,
    )

    assert result == RawResponse(200, b'{"ok": true}')

    factory.assert_called_once_with()
    opener.open.assert_called_once()

    request = opener.open.call_args.args[0]

    assert request.full_url == "https://example.com/resource"
    assert request.get_method() == method
    assert request.data == body
    assert request.get_header("Authorization") == "Bearer test-token"
    assert opener.open.call_args.kwargs == {"timeout": 10.0}

    response.read.assert_called_once_with()

    response_factory.assert_called_once_with(
        status_code=200,
        body=b'{"ok": true}',
    )

    manager.__enter__.assert_called_once_with()
    manager.__exit__.assert_called_once_with(None, None, None)


@pytest.mark.parametrize(
    "url",
    [
        None,
        123,
        "",
        "http://example.com",
        "ftp://example.com",
        "https:///resource",
        "https://user@example.com",
        "https://user:password@example.com",
        "https://example.com/#fragment",
        "https://example.com/#",
        "https://example.com/a b",
        "https://example.com/%ZZ",
        "https://example.com:",
        "https://example.com/\\resource",
    ],
)
def test_invalid_url_rejected_before_opener_creation(
    transport_context,
    url,
):
    opener, factory, response_factory, _, _ = transport_context

    with pytest.raises(
        ValueError,
        match="A valid HTTPS URL is required",
    ):
        execute(transport_context, url=url)

    factory.assert_not_called()
    opener.open.assert_not_called()
    response_factory.assert_not_called()


@pytest.mark.parametrize(
    "port",
    ["0", "-1", "65536", "invalid"],
)
def test_invalid_port_rejected_before_opener_creation(
    transport_context,
    port,
):
    opener, factory, response_factory, _, _ = transport_context

    with pytest.raises(
        ValueError,
        match="Invalid HTTPS URL port",
    ):
        execute(
            transport_context,
            url=f"https://example.com:{port}/resource",
        )

    factory.assert_not_called()
    opener.open.assert_not_called()
    response_factory.assert_not_called()


@pytest.mark.parametrize(
    "timeout",
    [
        True,
        False,
        None,
        "10",
        0,
        -1,
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_timeout_rejected_before_opener_creation(
    transport_context,
    timeout,
):
    opener, factory, response_factory, _, _ = transport_context

    with pytest.raises(
        ValueError,
        match="HTTP timeout must be positive and finite",
    ):
        execute(transport_context, timeout=timeout)

    factory.assert_not_called()
    opener.open.assert_not_called()
    response_factory.assert_not_called()


@pytest.mark.parametrize("timeout", [1, 0.25, 30.0])
def test_valid_timeout_forwarded_unchanged(
    transport_context,
    timeout,
):
    opener, _, _, _, _ = transport_context

    execute(transport_context, timeout=timeout)

    assert opener.open.call_args.kwargs["timeout"] == timeout


@pytest.mark.parametrize("status", [201, 204, 299])
def test_success_status_preserved(
    transport_context,
    status,
):
    _, _, _, response, _ = transport_context

    response.status = status
    response.read.return_value = b""

    assert execute(transport_context) == RawResponse(status, b"")


@pytest.mark.parametrize(
    "status",
    [301, 302, 307, 308, 400, 401, 403, 429, 500, 503],
)
def test_http_error_preserves_status_and_body_and_closes_stream(
    transport_context,
    status,
):
    opener, _, response_factory, _, _ = transport_context

    stream = BytesIO(b"error payload")

    error = HTTPError(
        url="https://example.com/resource",
        code=status,
        msg="HTTP error",
        hdrs={},
        fp=stream,
    )

    opener.open.side_effect = error

    result = execute(transport_context)

    assert result == RawResponse(status, b"error payload")
    assert stream.closed

    response_factory.assert_called_once_with(
        status_code=status,
        body=b"error payload",
    )

    opener.open.assert_called_once()


def test_http_error_stream_closed_when_read_fails(
    transport_context,
):
    opener, _, response_factory, _, _ = transport_context

    class FailingStream(BytesIO):
        def read(self, *args, **kwargs):
            raise OSError("read failed")

    stream = FailingStream(b"error payload")

    opener.open.side_effect = HTTPError(
        url="https://example.com/resource",
        code=500,
        msg="HTTP error",
        hdrs={},
        fp=stream,
    )

    with pytest.raises(OSError, match="read failed"):
        execute(transport_context)

    assert stream.closed
    response_factory.assert_not_called()


@pytest.mark.parametrize(
    "error",
    [
        TimeoutError("timeout"),
        URLError("network unavailable"),
        OSError("connection failed"),
    ],
)
def test_network_errors_propagate_without_retry(
    transport_context,
    error,
):
    opener, factory, response_factory, _, _ = transport_context

    opener.open.side_effect = error

    with pytest.raises(type(error)) as caught:
        execute(transport_context)

    assert caught.value is error

    factory.assert_called_once_with()
    opener.open.assert_called_once()
    response_factory.assert_not_called()


def test_success_response_context_exited_when_read_fails(
    transport_context,
):
    _, _, response_factory, response, manager = transport_context

    error = OSError("response read failed")
    response.read.side_effect = error

    with pytest.raises(OSError) as caught:
        execute(transport_context)

    assert caught.value is error

    manager.__exit__.assert_called_once()

    assert manager.__exit__.call_args.args[0] is OSError
    assert manager.__exit__.call_args.args[1] is error

    response_factory.assert_not_called()


def test_success_response_context_exited_when_factory_fails(
    transport_context,
):
    _, _, response_factory, _, manager = transport_context

    error = RuntimeError("response construction failed")
    response_factory.side_effect = error

    with pytest.raises(RuntimeError) as caught:
        execute(transport_context)

    assert caught.value is error

    manager.__exit__.assert_called_once()

    assert manager.__exit__.call_args.args[0] is RuntimeError
    assert manager.__exit__.call_args.args[1] is error


def test_http_error_closed_before_response_factory_runs(
    transport_context,
):
    opener, _, response_factory, _, _ = transport_context

    stream = BytesIO(b"error payload")

    opener.open.side_effect = HTTPError(
        url="https://example.com/resource",
        code=400,
        msg="HTTP error",
        hdrs={},
        fp=stream,
    )

    def build_response(**kwargs):
        assert stream.closed
        return RawResponse(**kwargs)

    response_factory.side_effect = build_response

    assert execute(transport_context) == RawResponse(
        400,
        b"error payload",
    )


def test_opener_factory_failure_propagates(
    transport_context,
):
    opener, factory, response_factory, _, _ = transport_context

    error = RuntimeError("opener creation failed")
    factory.side_effect = error

    with pytest.raises(RuntimeError) as caught:
        execute(transport_context)

    assert caught.value is error

    factory.assert_called_once_with()
    opener.open.assert_not_called()
    response_factory.assert_not_called()


def test_invalid_url_takes_precedence_over_invalid_timeout(
    transport_context,
):
    _, factory, _, _, _ = transport_context

    with pytest.raises(
        ValueError,
        match="A valid HTTPS URL is required",
    ):
        execute(
            transport_context,
            url="http://example.com",
            timeout=0,
        )

    factory.assert_not_called()


def test_invalid_timeout_takes_precedence_over_invalid_port(
    transport_context,
):
    _, factory, _, _, _ = transport_context

    with pytest.raises(
        ValueError,
        match="HTTP timeout must be positive and finite",
    ):
        execute(
            transport_context,
            url="https://example.com:invalid",
            timeout=0,
        )

    factory.assert_not_called()
