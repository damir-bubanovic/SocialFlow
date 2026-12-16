"""Independent tests for verification credential validation."""

from unittest.mock import Mock

import pytest

from socialflow.core.destination import PublishingDestination

from socialflow.modules.accounts.views.accounts_page.verification_credentials import (
    VerificationCredentialValidator,
)


def make_validator(provider):
    return VerificationCredentialValidator(
        revision_provider=lambda: provider,
    )


@pytest.mark.parametrize("revision", [0, 1, 7, 100])
def test_read_revision_accepts_nonnegative_integers(revision):
    provider = Mock(return_value=revision)
    validator = make_validator(provider)

    assert validator.read_revision("credential-key") == revision

    provider.assert_called_once_with("credential-key")


@pytest.mark.parametrize(
    "revision",
    [
        None,
        True,
        False,
        -1,
        -100,
        1.0,
        "7",
        float("nan"),
        float("inf"),
        object(),
    ],
)
def test_read_revision_rejects_invalid_values(revision):
    provider = Mock(return_value=revision)
    validator = make_validator(provider)

    assert validator.read_revision("credential-key") is None

    provider.assert_called_once_with("credential-key")


@pytest.mark.parametrize(
    "exception",
    [
        RuntimeError,
        OSError,
        ValueError,
    ],
)
def test_read_revision_fails_closed_on_provider_error(exception):
    provider = Mock(side_effect=exception("unavailable"))
    validator = make_validator(provider)

    assert validator.read_revision("credential-key") is None

    provider.assert_called_once_with("credential-key")


def test_read_revision_without_provider_returns_none():
    validator = make_validator(None)

    assert validator.read_revision("credential-key") is None


def test_read_revision_resolves_current_provider():
    first = Mock(return_value=7)
    second = Mock(return_value=12)

    resolver = Mock(
        side_effect=[first, second, None],
    )

    validator = VerificationCredentialValidator(
        revision_provider=resolver,
    )

    assert validator.read_revision("credential-key") == 7
    assert validator.read_revision("credential-key") == 12
    assert validator.read_revision("credential-key") is None

    first.assert_called_once_with("credential-key")
    second.assert_called_once_with("credential-key")

    assert resolver.call_count == 3


def test_disabled_tracking_does_not_read_context_or_revision():
    validator = make_validator(None)

    context = Mock()
    reader = Mock()

    assert validator.revision_matches(
        active_context=context,
        read_revision=reader,
    ) is True

    context.assert_not_called()
    reader.assert_not_called()


@pytest.mark.parametrize(
    "captured_context",
    [
        (None, None),
        (None, 7),
        ("credential-key", None),
    ],
)
def test_incomplete_context_fails_closed(captured_context):
    provider = Mock()
    validator = make_validator(provider)

    context = Mock(return_value=captured_context)
    reader = Mock()

    assert validator.revision_matches(
        active_context=context,
        read_revision=reader,
    ) is False

    context.assert_called_once_with()
    reader.assert_not_called()
    provider.assert_not_called()


@pytest.mark.parametrize(
    ("captured", "current", "expected"),
    [
        (7, 7, True),
        (7, 8, False),
        (7, 6, False),
        (7, None, False),
        (0, 0, True),
        (0, 1, False),
    ],
)
def test_revision_matching(captured, current, expected):
    provider = Mock()
    validator = make_validator(provider)

    context = Mock(
        return_value=("credential-key", captured),
    )

    reader = Mock(return_value=current)

    assert validator.revision_matches(
        active_context=context,
        read_revision=reader,
    ) is expected

    context.assert_called_once_with()
    reader.assert_called_once_with("credential-key")
    provider.assert_not_called()


def test_revision_matching_preserves_callback_order():
    events = []

    def resolve_provider():
        events.append("resolve")
        return Mock()

    def active_context():
        events.append("context")
        return "credential-key", 7

    def read_revision(key):
        events.append(("read", key))
        return 7

    validator = VerificationCredentialValidator(
        revision_provider=resolve_provider,
    )

    assert validator.revision_matches(
        active_context=active_context,
        read_revision=read_revision,
    ) is True

    assert events == [
        "resolve",
        "context",
        ("read", "credential-key"),
    ]


def test_revision_matching_observes_provider_availability():
    provider = Mock()
    resolver = Mock(side_effect=[None, provider, None])

    validator = VerificationCredentialValidator(
        revision_provider=resolver,
    )

    context = Mock(
        return_value=("credential-key", 7),
    )

    reader = Mock(return_value=8)

    assert validator.revision_matches(
        active_context=context,
        read_revision=reader,
    ) is True

    assert validator.revision_matches(
        active_context=context,
        read_revision=reader,
    ) is False

    assert validator.revision_matches(
        active_context=context,
        read_revision=reader,
    ) is True

    assert resolver.call_count == 3

    context.assert_called_once_with()
    reader.assert_called_once_with("credential-key")

@pytest.mark.parametrize(
    ("destination", "expected"),
    [
        (
            PublishingDestination.WORDPRESS,
            "wordpress:account-123:application_password",
        ),
        (
            PublishingDestination.FACEBOOK,
            "facebook:account-123:page_access_token",
        ),
    ],
)
def test_credential_key_resolves_provider_specific_key(
    destination,
    expected,
):
    account = Mock()
    account.id = "account-123"
    account.destination = destination
    account.instagram_config = None

    assert (
        VerificationCredentialValidator.credential_key(account)
        == expected
    )


@pytest.mark.parametrize(
    "instagram_user_id",
    ["17841400000000123", " 17841400000000123 "],
)
def test_instagram_credential_key_is_identity_bound(
    instagram_user_id,
):
    account = Mock()
    account.id = "account-123"
    account.destination = PublishingDestination.INSTAGRAM

    config = Mock()
    config.is_complete.return_value = True
    config.instagram_user_id = instagram_user_id

    account.instagram_config = config

    assert (
        VerificationCredentialValidator.credential_key(account)
        == "instagram:account-123:17841400000000123:access_token"
    )


def test_instagram_credential_key_rejects_missing_configuration():
    account = Mock()
    account.id = "account-123"
    account.destination = PublishingDestination.INSTAGRAM
    account.instagram_config = None

    assert (
        VerificationCredentialValidator.credential_key(account)
        is None
    )


def test_instagram_credential_key_rejects_incomplete_configuration():
    account = Mock()
    account.id = "account-123"
    account.destination = PublishingDestination.INSTAGRAM

    config = Mock()
    config.is_complete.return_value = False

    account.instagram_config = config

    assert (
        VerificationCredentialValidator.credential_key(account)
        is None
    )

    config.is_complete.assert_called_once_with()


@pytest.mark.parametrize("destination", [None, "unsupported"])
def test_credential_key_rejects_unsupported_destination(destination):
    account = Mock()
    account.id = "account-123"
    account.destination = destination

    assert (
        VerificationCredentialValidator.credential_key(account)
        is None
    )


def test_instagram_credential_key_changes_with_provider_identity():
    account = Mock()
    account.id = "account-123"
    account.destination = PublishingDestination.INSTAGRAM

    config = Mock()
    config.is_complete.return_value = True
    config.instagram_user_id = "17841400000000123"

    account.instagram_config = config

    first = VerificationCredentialValidator.credential_key(account)

    config.instagram_user_id = "17841400000000456"

    second = VerificationCredentialValidator.credential_key(account)

    assert first == (
        "instagram:account-123:17841400000000123:access_token"
    )

    assert second == (
        "instagram:account-123:17841400000000456:access_token"
    )

    assert first != second


def test_credential_key_resolution_does_not_read_revision():
    resolver = Mock()

    validator = VerificationCredentialValidator(
        revision_provider=resolver,
    )

    account = Mock()
    account.id = "account-123"
    account.destination = PublishingDestination.WORDPRESS

    assert validator.credential_key(account) == (
        "wordpress:account-123:application_password"
    )

    resolver.assert_not_called()
