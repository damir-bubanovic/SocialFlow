import ssl
from unittest.mock import Mock, call
from urllib.request import (
    HTTPRedirectHandler,
    HTTPSHandler,
    OpenerDirector,
    Request,
    build_opener,
)

import pytest

from socialflow.core.https_opener_factory import (
    HttpsOpenerFactory,
    NoRedirectHandler,
)


@pytest.fixture
def factory_context():
    operations = Mock()

    operations.create_context.return_value = object()
    operations.https_handler.return_value = object()
    operations.redirect_handler.return_value = object()
    operations.build_opener.return_value = object()

    return operations


def create(operations):
    return HttpsOpenerFactory.create(
        build_opener=operations.build_opener,
        https_handler=operations.https_handler,
        create_context=operations.create_context,
        redirect_handler=operations.redirect_handler,
    )


def test_returns_constructed_opener(factory_context):
    operations = factory_context

    assert create(operations) is (
        operations.build_opener.return_value
    )


def test_preserves_construction_order_and_arguments(
    factory_context,
):
    operations = factory_context

    create(operations)

    assert operations.mock_calls == [
        call.create_context(),
        call.https_handler(
            context=operations.create_context.return_value,
        ),
        call.redirect_handler(),
        call.build_opener(
            operations.https_handler.return_value,
            operations.redirect_handler.return_value,
        ),
    ]


def test_creates_fresh_context_for_every_opener(
    factory_context,
):
    operations = factory_context

    first_context = object()
    second_context = object()

    operations.create_context.side_effect = [
        first_context,
        second_context,
    ]

    create(operations)
    create(operations)

    assert operations.create_context.call_count == 2

    assert operations.https_handler.call_args_list == [
        call(context=first_context),
        call(context=second_context),
    ]


def test_creates_fresh_redirect_handler_for_every_opener(
    factory_context,
):
    operations = factory_context

    first_handler = object()
    second_handler = object()

    operations.redirect_handler.side_effect = [
        first_handler,
        second_handler,
    ]

    create(operations)
    create(operations)

    assert operations.redirect_handler.call_count == 2

    assert operations.build_opener.call_args_list == [
        call(
            operations.https_handler.return_value,
            first_handler,
        ),
        call(
            operations.https_handler.return_value,
            second_handler,
        ),
    ]


@pytest.mark.parametrize(
    ("failure_stage", "expected_calls"),
    [
        ("create_context", 1),
        ("https_handler", 2),
        ("redirect_handler", 3),
        ("build_opener", 4),
    ],
)
def test_construction_failure_propagates_without_retry(
    factory_context,
    failure_stage,
    expected_calls,
):
    operations = factory_context

    error = RuntimeError("construction failed")

    getattr(operations, failure_stage).side_effect = error

    with pytest.raises(RuntimeError) as caught:
        create(operations)

    assert caught.value is error
    assert len(operations.mock_calls) == expected_calls

    getattr(
        operations,
        failure_stage,
    ).assert_called_once()


@pytest.mark.parametrize(
    "status",
    [301, 302, 303, 307, 308],
)
@pytest.mark.parametrize(
    "destination",
    [
        "https://example.com/another",
        "https://other.example.com/resource",
        "http://example.com/resource",
    ],
)
def test_redirect_request_is_rejected(
    status,
    destination,
):
    handler = NoRedirectHandler()

    request = Request(
        "https://example.com/resource",
        headers={"Authorization": "Bearer test-token"},
    )

    result = handler.redirect_request(
        request,
        None,
        status,
        "Redirect",
        {},
        destination,
    )

    assert result is None


def test_redirect_handler_uses_urllib_contract():
    assert isinstance(
        NoRedirectHandler(),
        HTTPRedirectHandler,
    )


def test_real_opener_uses_secure_tls_defaults():
    opener = HttpsOpenerFactory.create(
        build_opener=build_opener,
        https_handler=HTTPSHandler,
        create_context=ssl.create_default_context,
        redirect_handler=NoRedirectHandler,
    )

    assert isinstance(opener, OpenerDirector)

    https_handlers = [
        handler
        for handler in opener.handlers
        if isinstance(handler, HTTPSHandler)
    ]

    assert len(https_handlers) == 1

    context = https_handlers[0]._context

    assert isinstance(context, ssl.SSLContext)
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname is True


def test_real_opener_has_only_blocking_redirect_handler():
    opener = HttpsOpenerFactory.create(
        build_opener=build_opener,
        https_handler=HTTPSHandler,
        create_context=ssl.create_default_context,
        redirect_handler=NoRedirectHandler,
    )

    redirect_handlers = [
        handler
        for handler in opener.handlers
        if isinstance(handler, HTTPRedirectHandler)
    ]

    assert len(redirect_handlers) == 1
    assert isinstance(
        redirect_handlers[0],
        NoRedirectHandler,
    )


def test_real_openers_do_not_share_tls_contexts():
    def create_opener():
        return HttpsOpenerFactory.create(
            build_opener=build_opener,
            https_handler=HTTPSHandler,
            create_context=ssl.create_default_context,
            redirect_handler=NoRedirectHandler,
        )

    first = create_opener()
    second = create_opener()

    first_handler = next(
        handler
        for handler in first.handlers
        if isinstance(handler, HTTPSHandler)
    )

    second_handler = next(
        handler
        for handler in second.handlers
        if isinstance(handler, HTTPSHandler)
    )

    assert first is not second
    assert first_handler is not second_handler
    assert first_handler._context is not second_handler._context
