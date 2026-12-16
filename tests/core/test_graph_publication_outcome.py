"""Regression tests for Graph publication outcome classification."""

from unittest.mock import Mock

import pytest

from socialflow.core.graph_api_error import GraphApiError
from socialflow.core.graph_publication_outcome import (
    is_graph_publication_outcome_unknown,
)
from socialflow.modules.facebook.api.facebook_api_error import (
    FacebookApiError,
)
from socialflow.modules.facebook.services import (
    facebook_publishing_service,
)
from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)
from socialflow.modules.instagram.services import (
    instagram_publishing_service,
)


@pytest.fixture(params=[
    GraphApiError,
    FacebookApiError,
    InstagramApiError,
])
def error_class(request):
    return request.param


@pytest.mark.parametrize("status", [
    None,
    100,
    200,
    201,
    204,
    301,
    399,
    408,
    500,
    503,
    599,
])
def test_unconfirmed_status_is_unknown(error_class, status):
    error = error_class(
        message="private-test-marker",
        status_code=status,
        code=190,
    )

    assert is_graph_publication_outcome_unknown(error) is True


@pytest.mark.parametrize("status", [
    400,
    401,
    403,
    404,
    407,
    409,
    422,
    429,
    499,
])
def test_structured_client_rejection_is_not_unknown(
    error_class,
    status,
):
    error = error_class(
        message="private-test-marker",
        status_code=status,
        code=190,
    )

    assert is_graph_publication_outcome_unknown(error) is False


@pytest.mark.parametrize("status", [
    400,
    401,
    408,
    429,
    499,
])
def test_missing_error_code_leaves_outcome_unknown(
    error_class,
    status,
):
    error = error_class(
        message="private-test-marker",
        status_code=status,
        code=None,
    )

    assert is_graph_publication_outcome_unknown(error) is True


@pytest.mark.parametrize("code", [0, 4, 190])
def test_present_error_code_is_not_treated_as_missing(
    error_class,
    code,
):
    error = error_class(
        message="private-test-marker",
        status_code=400,
        code=code,
    )

    assert is_graph_publication_outcome_unknown(error) is False


@pytest.mark.parametrize("transient", [False, True])
@pytest.mark.parametrize("status,expected", [
    (400, False),
    (408, True),
    (429, False),
    (500, True),
])
def test_transient_flag_does_not_determine_outcome(
    error_class,
    transient,
    status,
    expected,
):
    error = error_class(
        message="private-test-marker",
        status_code=status,
        code=4,
        is_transient=transient,
    )

    assert is_graph_publication_outcome_unknown(error) is expected


@pytest.mark.parametrize("status,expected", [
    (400, False),
    (500, True),
])
def test_policy_does_not_modify_error(
    error_class,
    status,
    expected,
):
    error = error_class(
        message="private-test-marker",
        status_code=status,
        code=190,
        subcode=123,
        is_transient=True,
        error_type="private-error-type",
    )

    before = (
        error.message,
        error.status_code,
        error.code,
        error.subcode,
        error.is_transient,
        error.error_type,
        error.args,
    )

    assert is_graph_publication_outcome_unknown(error) is expected

    after = (
        error.message,
        error.status_code,
        error.code,
        error.subcode,
        error.is_transient,
        error.error_type,
        error.args,
    )

    assert after == before


@pytest.mark.parametrize("module,service,error_class", [
    (
        facebook_publishing_service,
        facebook_publishing_service.FacebookPublishingService,
        FacebookApiError,
    ),
    (
        instagram_publishing_service,
        instagram_publishing_service.InstagramPublishingService,
        InstagramApiError,
    ),
])
@pytest.mark.parametrize("expected", [False, True])
def test_provider_delegate_uses_shared_policy(
    monkeypatch,
    module,
    service,
    error_class,
    expected,
):
    policy = Mock(return_value=expected)

    monkeypatch.setattr(
        module,
        "is_graph_publication_outcome_unknown",
        policy,
    )

    error = error_class(
        message="private-test-marker",
        status_code=400,
        code=190,
    )

    assert service._is_publication_outcome_unknown(error) is expected

    policy.assert_called_once_with(error)
    assert policy.call_args.args[0] is error


@pytest.mark.parametrize("service,error_class", [
    (
        facebook_publishing_service.FacebookPublishingService,
        FacebookApiError,
    ),
    (
        instagram_publishing_service.InstagramPublishingService,
        InstagramApiError,
    ),
])
@pytest.mark.parametrize("status,code,expected", [
    (None, 190, True),
    (400, 190, False),
    (400, None, True),
    (408, 190, True),
    (429, 4, False),
    (499, 190, False),
    (500, 190, True),
])
def test_provider_delegate_preserves_outcome(
    service,
    error_class,
    status,
    code,
    expected,
):
    error = error_class(
        message="private-test-marker",
        status_code=status,
        code=code,
    )

    assert service._is_publication_outcome_unknown(error) is expected
    assert is_graph_publication_outcome_unknown(error) is expected
