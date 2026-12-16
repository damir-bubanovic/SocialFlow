"""Independent tests for the active verification request context."""

from unittest.mock import Mock

import pytest

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.views.accounts_page.verification_context import (
    ActiveVerificationContext,
)


PROVIDERS = (
    PublishingDestination.WORDPRESS,
    PublishingDestination.FACEBOOK,
    PublishingDestination.INSTAGRAM,
)


def make_account(destination):
    account = Mock(spec=Account)
    account.id = object()
    account.destination = destination
    return account


def assert_empty(context):
    assert context.account_id is None
    assert context.destination is None
    assert context.account is None
    assert context.credential_key is None
    assert context.credential_revision is None
    assert context.credential_context() == (None, None)


def test_initial_context_is_empty():
    context = ActiveVerificationContext()

    assert_empty(context)


@pytest.mark.parametrize("destination", PROVIDERS)
def test_begin_captures_original_request(destination):
    context = ActiveVerificationContext()
    account = make_account(destination)

    context.begin(account, "credential-key", 7)

    assert context.account_id is account.id
    assert context.destination is destination
    assert context.account is account
    assert context.credential_key == "credential-key"
    assert context.credential_revision == 7
    assert context.credential_context() == (
        "credential-key",
        7,
    )


@pytest.mark.parametrize("destination", PROVIDERS)
def test_begin_supports_disabled_credential_tracking(destination):
    context = ActiveVerificationContext()
    account = make_account(destination)

    context.begin(account, None, None)

    assert context.account_id is account.id
    assert context.destination is destination
    assert context.account is account
    assert context.credential_context() == (None, None)


@pytest.mark.parametrize("destination", PROVIDERS)
def test_finish_without_active_request_is_rejected(destination):
    context = ActiveVerificationContext()

    assert context.finish(destination) is False

    assert_empty(context)


@pytest.mark.parametrize("destination", PROVIDERS)
def test_matching_provider_clears_entire_context(destination):
    context = ActiveVerificationContext()
    account = make_account(destination)

    context.begin(account, "credential-key", 7)

    assert context.finish(destination) is True

    assert_empty(context)


@pytest.mark.parametrize(
    ("origin", "other"),
    [
        (origin, other)
        for origin in PROVIDERS
        for other in PROVIDERS
        if origin != other
    ],
)
def test_unrelated_provider_cannot_clear_context(origin, other):
    context = ActiveVerificationContext()
    account = make_account(origin)

    context.begin(account, "credential-key", 7)

    assert context.finish(other) is False

    assert context.account_id is account.id
    assert context.destination is origin
    assert context.account is account
    assert context.credential_context() == (
        "credential-key",
        7,
    )


def test_repeated_completion_is_rejected():
    context = ActiveVerificationContext()
    destination = PublishingDestination.WORDPRESS
    account = make_account(destination)

    context.begin(account, "credential-key", 7)

    assert context.finish(destination) is True
    assert context.finish(destination) is False

    assert_empty(context)


def test_context_can_be_reused_after_completion():
    context = ActiveVerificationContext()

    first = make_account(PublishingDestination.WORDPRESS)
    second = make_account(PublishingDestination.INSTAGRAM)

    context.begin(first, "first-key", 7)

    assert context.finish(first.destination) is True

    context.begin(second, "second-key", 12)

    assert context.account_id is second.id
    assert context.destination is second.destination
    assert context.account is second
    assert context.credential_context() == (
        "second-key",
        12,
    )

    assert context.finish(first.destination) is False
    assert context.account is second

    assert context.finish(second.destination) is True

    assert_empty(context)


def test_context_instances_do_not_share_state():
    first = ActiveVerificationContext()
    second = ActiveVerificationContext()

    account = make_account(PublishingDestination.FACEBOOK)

    first.begin(account, "credential-key", 7)

    assert_empty(second)

    assert first.account is account
    assert first.credential_context() == (
        "credential-key",
        7,
    )


def test_zero_credential_revision_is_preserved():
    context = ActiveVerificationContext()
    account = make_account(PublishingDestination.INSTAGRAM)

    context.begin(account, "credential-key", 0)

    assert context.credential_context() == (
        "credential-key",
        0,
    )
