import inspect
from abc import ABC
from dataclasses import FrozenInstanceError, fields
from typing import get_args, get_origin
from unittest.mock import patch

import pytest

from socialflow.core.graph_http_transport import (
    GraphHttpTransport,
)
from socialflow.modules.facebook.api.facebook_http_transport import (
    FacebookHttpResponse,
    FacebookHttpTransport,
)
from socialflow.modules.facebook.api.urllib_facebook_http_transport import (
    UrllibFacebookHttpTransport,
)
from socialflow.modules.instagram.api.instagram_http_transport import (
    InstagramHttpResponse,
    InstagramHttpTransport,
)
from socialflow.modules.instagram.api.urllib_instagram_http_transport import (
    UrllibInstagramHttpTransport,
)


@pytest.fixture(
    params=[
        (
            FacebookHttpTransport,
            FacebookHttpResponse,
            UrllibFacebookHttpTransport,
        ),
        (
            InstagramHttpTransport,
            InstagramHttpResponse,
            UrllibInstagramHttpTransport,
        ),
    ],
    ids=["facebook", "instagram"],
)
def provider(request):
    return request.param


def test_shared_contract_is_abstract():
    assert issubclass(GraphHttpTransport, ABC)
    assert inspect.isabstract(GraphHttpTransport)
    assert GraphHttpTransport.__abstractmethods__ == {
        "get",
        "post",
    }


def test_shared_contract_cannot_be_instantiated():
    with pytest.raises(TypeError):
        GraphHttpTransport()


def test_shared_contract_has_no_delete_requirement():
    assert not hasattr(GraphHttpTransport, "delete")


def test_response_type_parameter_is_covariant():
    parameters = GraphHttpTransport.__parameters__

    assert len(parameters) == 1
    assert parameters[0].__covariant__ is True
    assert parameters[0].__contravariant__ is False


@pytest.mark.parametrize(
    "method, parameters",
    [
        (
            "get",
            ("self", "url", "headers", "timeout"),
        ),
        (
            "post",
            ("self", "url", "headers", "body", "timeout"),
        ),
    ],
)
def test_shared_method_signature(method, parameters):
    signature = inspect.signature(
        getattr(GraphHttpTransport, method)
    )

    assert tuple(signature.parameters) == parameters

    assert all(
        parameter.kind
        is inspect.Parameter.POSITIONAL_OR_KEYWORD
        for parameter in signature.parameters.values()
    )

    assert all(
        parameter.default is inspect.Parameter.empty
        for parameter in signature.parameters.values()
    )

    assert (
        signature.return_annotation
        is GraphHttpTransport.__parameters__[0]
    )


def test_provider_contract_inherits_shared_contract(provider):
    contract, _, _ = provider

    assert issubclass(contract, GraphHttpTransport)
    assert inspect.isabstract(contract)
    assert contract.__abstractmethods__ == {
        "get",
        "post",
    }


def test_provider_contract_specializes_response_type(provider):
    contract, response_type, _ = provider

    generic_base = contract.__orig_bases__[0]

    assert get_origin(generic_base) is GraphHttpTransport
    assert get_args(generic_base) == (response_type,)


def test_provider_contract_cannot_be_instantiated(provider):
    contract, _, _ = provider

    with pytest.raises(TypeError):
        contract()


def test_provider_inherits_common_methods(provider):
    contract, _, _ = provider

    assert contract.get is GraphHttpTransport.get
    assert contract.post is GraphHttpTransport.post


@pytest.mark.parametrize(
    "implemented",
    ["neither", "get", "post"],
)
def test_incomplete_subclasses_remain_abstract(
    provider,
    implemented,
):
    contract, response_type, _ = provider

    def get(self, url, headers, timeout):
        return response_type(200, b"{}")

    def post(self, url, headers, body, timeout):
        return response_type(200, body)

    namespace = {}

    if implemented == "get":
        namespace["get"] = get

    if implemented == "post":
        namespace["post"] = post

    incomplete = type(
        "IncompleteTransport",
        (contract,),
        namespace,
    )

    assert inspect.isabstract(incomplete)

    expected = {"get", "post"}

    expected.discard(implemented)

    assert incomplete.__abstractmethods__ == expected

    with pytest.raises(TypeError):
        incomplete()


def test_complete_subclass_requires_only_get_and_post(provider):
    contract, response_type, _ = provider

    class CompleteTransport(contract):
        def get(self, url, headers, timeout):
            return response_type(200, b"{}")

        def post(self, url, headers, body, timeout):
            return response_type(201, body)

    assert not inspect.isabstract(CompleteTransport)

    transport = CompleteTransport()

    assert isinstance(transport, contract)
    assert isinstance(transport, GraphHttpTransport)

    response = transport.get(
        "https://example.com",
        {},
        5.0,
    )

    assert type(response) is response_type
    assert response.status_code == 200
    assert response.body == b"{}"

    response = transport.post(
        "https://example.com",
        {},
        b"payload",
        5.0,
    )

    assert type(response) is response_type
    assert response.status_code == 201
    assert response.body == b"payload"


def test_concrete_transport_preserves_nominal_identity(provider):
    contract, _, implementation = provider

    assert not inspect.isabstract(implementation)
    assert implementation.__abstractmethods__ == frozenset()

    transport = implementation()

    assert isinstance(transport, contract)
    assert isinstance(transport, GraphHttpTransport)


def test_response_dataclass_fields_are_preserved(provider):
    _, response_type, _ = provider

    assert [
        (field.name, field.type)
        for field in fields(response_type)
    ] == [
        ("status_code", int),
        ("body", bytes),
    ]

    assert response_type.__match_args__ == (
        "status_code",
        "body",
    )


@pytest.mark.parametrize(
    "attribute, value",
    [
        ("status_code", 500),
        ("body", b"changed"),
    ],
)
def test_response_remains_frozen(
    provider,
    attribute,
    value,
):
    _, response_type, _ = provider

    response = response_type(200, b"{}")

    with pytest.raises(FrozenInstanceError):
        setattr(response, attribute, value)


def test_response_remains_slotted(provider):
    _, response_type, _ = provider

    response = response_type(200, b"{}")

    assert not hasattr(response, "__dict__")
    assert response_type.__slots__ == (
        "status_code",
        "body",
    )


def test_response_equality_and_hash_are_preserved(provider):
    _, response_type, _ = provider

    first = response_type(200, b"{}")
    second = response_type(200, b"{}")
    different = response_type(201, b"{}")

    assert first == second
    assert first != different
    assert hash(first) == hash(second)


def test_provider_response_types_remain_distinct():
    facebook = FacebookHttpResponse(200, b"{}")
    instagram = InstagramHttpResponse(200, b"{}")

    assert type(facebook) is FacebookHttpResponse
    assert type(instagram) is InstagramHttpResponse

    assert not isinstance(facebook, InstagramHttpResponse)
    assert not isinstance(instagram, FacebookHttpResponse)

    assert facebook != instagram


def test_provider_transport_types_remain_distinct():
    facebook = UrllibFacebookHttpTransport()
    instagram = UrllibInstagramHttpTransport()

    assert not isinstance(facebook, InstagramHttpTransport)
    assert not isinstance(instagram, FacebookHttpTransport)


def test_facebook_delete_remains_optional():
    class ReadWriteTransport(FacebookHttpTransport):
        def get(self, url, headers, timeout):
            return FacebookHttpResponse(200, b"{}")

        def post(self, url, headers, body, timeout):
            return FacebookHttpResponse(200, body)

    assert not inspect.isabstract(ReadWriteTransport)

    transport = ReadWriteTransport()

    with pytest.raises(NotImplementedError) as caught:
        transport.delete(
            "https://example.com",
            {},
            5.0,
        )

    assert str(caught.value) == (
        "DELETE is not supported by this HTTP transport."
    )


def test_facebook_delete_signature_is_preserved():
    signature = inspect.signature(
        FacebookHttpTransport.delete
    )

    assert tuple(signature.parameters) == (
        "self",
        "url",
        "headers",
        "timeout",
    )

    assert (
        signature.return_annotation
        is FacebookHttpResponse
    )

    assert not getattr(
        FacebookHttpTransport.delete,
        "__isabstractmethod__",
        False,
    )


def test_instagram_has_no_delete_capability():
    assert not hasattr(InstagramHttpTransport, "delete")
    assert not hasattr(
        UrllibInstagramHttpTransport(),
        "delete",
    )


@pytest.mark.parametrize("method", ["get", "post"])
def test_concrete_transport_delegates_to_request(
    provider,
    method,
):
    _, response_type, implementation = provider

    transport = implementation()

    url = "https://example.com/resource"
    headers = {"Accept": "application/json"}
    timeout = 5.0
    body = b"payload"

    response = response_type(200, b"{}")

    expected = {
        "url": url,
        "headers": headers,
        "timeout": timeout,
        "method": method.upper(),
    }

    with patch.object(
        implementation,
        "_request",
        return_value=response,
    ) as request:
        if method == "get":
            result = transport.get(
                url,
                headers,
                timeout,
            )
        else:
            result = transport.post(
                url,
                headers,
                body,
                timeout,
            )

            expected["body"] = body

    request.assert_called_once_with(**expected)

    assert result is response
    assert type(result) is response_type


def test_facebook_concrete_delete_delegates_to_request():
    response = FacebookHttpResponse(
        200,
        b'{"success":true}',
    )

    url = "https://example.com/resource"
    headers = {"Accept": "application/json"}

    with patch.object(
        UrllibFacebookHttpTransport,
        "_request",
        return_value=response,
    ) as request:
        result = UrllibFacebookHttpTransport().delete(
            url,
            headers,
            5.0,
        )

    request.assert_called_once_with(
        url=url,
        headers=headers,
        timeout=5.0,
        method="DELETE",
    )

    assert result is response


@pytest.mark.parametrize(
    "body",
    [
        None,
        "payload",
        bytearray(b"payload"),
        memoryview(b"payload"),
        123,
    ],
)
def test_invalid_post_body_never_reaches_request(
    provider,
    body,
):
    _, _, implementation = provider

    with patch.object(
        implementation,
        "_request",
    ) as request:
        with pytest.raises(ValueError) as caught:
            implementation().post(
                "https://example.com",
                {},
                body,
                5.0,
            )

    assert str(caught.value) == (
        "HTTP request body must be bytes."
    )

    request.assert_not_called()


def test_shared_contract_supports_new_response_types():
    class ExampleResponse:
        pass

    class ExampleTransport(
        GraphHttpTransport[ExampleResponse]
    ):
        def get(self, url, headers, timeout):
            return ExampleResponse()

        def post(self, url, headers, body, timeout):
            return ExampleResponse()

    transport = ExampleTransport()

    assert isinstance(transport, GraphHttpTransport)

    assert type(
        transport.get("https://example.com", {}, 5.0)
    ) is ExampleResponse

    assert type(
        transport.post(
            "https://example.com",
            {},
            b"{}",
            5.0,
        )
    ) is ExampleResponse

    assert not hasattr(transport, "delete")
