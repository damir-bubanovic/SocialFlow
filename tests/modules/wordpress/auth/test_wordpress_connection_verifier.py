from urllib.error import URLError
from unittest.mock import Mock

import pytest

from socialflow.application.credentials.credential_store import (
    CredentialStore,
)
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.models.connection_status import (
    ConnectionStatus,
)
from socialflow.modules.accounts.models.wordpress_connection_config import (
    WordPressConnectionConfig,
)
from socialflow.core.destination import (
    PublishingDestination,
)
from socialflow.modules.wordpress.auth.wordpress_connection_verifier import (
    WordPressConnectionVerifier,
)
from socialflow.modules.accounts.services.wordpress_credential_keys import (
    WordPressCredentialKeys,
)
from socialflow.modules.wordpress.api.wordpress_http_client import (
    WordPressHttpClient,
    WordPressHttpResponse,
)


class FakeCredentialStore(CredentialStore):
    """In-memory credential store for tests."""

    def __init__(self) -> None:
        self._secrets: dict[str, str] = {}

    def save(self, key: str, secret: str) -> None:
        self._secrets[key] = secret

    def get(self, key: str) -> str | None:
        return self._secrets.get(key)

    def delete(self, key: str) -> None:
        self._secrets.pop(key, None)


class FakeWordPressHttpClient(WordPressHttpClient):
    """Simulate WordPress HTTP responses without network requests."""

    def __init__(self, status_code: int = 200) -> None:
        self.status_code = status_code

    def get_authenticated_user(
        self,
        site_url: str,
        username: str,
        application_password: str,
    ) -> WordPressHttpResponse:
        return WordPressHttpResponse(
            status_code=self.status_code,
        )


def test_wordpress_verifier_reports_missing_credentials() -> None:
    account = Account(
        name="My WordPress Site",
        destination=PublishingDestination.WORDPRESS,
    )

    verifier = WordPressConnectionVerifier(
        credential_store=FakeCredentialStore(),
        http_client=FakeWordPressHttpClient(),
    )

    result = verifier.verify(
        account,
        WordPressConnectionConfig(
            site_url="https://example.com",
            username="admin",
        ),
    )

    assert result.status == ConnectionStatus.INVALID_CREDENTIALS
    assert result.is_connected is False
    assert "password is missing" in result.message


def test_wordpress_verifier_reads_stored_credentials() -> None:
    account = Account(
        name="My WordPress Site",
        destination=PublishingDestination.WORDPRESS,
    )

    credential_store = FakeCredentialStore()

    credential_store.save(
        WordPressCredentialKeys.application_password(account),
        "test-application-password",
    )

    verifier = WordPressConnectionVerifier(
        credential_store=credential_store,
        http_client=FakeWordPressHttpClient(status_code=200),
    )

    result = verifier.verify(
        account,
        WordPressConnectionConfig(
            site_url="https://example.com",
            username="admin",
        ),
    )

    assert result.status == ConnectionStatus.CONNECTED
    assert result.is_connected is True
    assert "verified successfully" in result.message


def test_wordpress_verifier_rejects_http() -> None:
    account = Account(
        name="My WordPress Site",
        destination=PublishingDestination.WORDPRESS,
    )

    verifier = WordPressConnectionVerifier(
        credential_store=FakeCredentialStore(),
        http_client=FakeWordPressHttpClient(),
    )

    result = verifier.verify(
        account,
        WordPressConnectionConfig(
            site_url="http://example.com",
            username="admin",
        ),
    )

    assert result.status == ConnectionStatus.ERROR
    assert result.is_connected is False
    assert "HTTPS" in result.message


def test_wordpress_verifier_rejects_missing_configuration() -> None:
    account = Account(
        name="My WordPress Site",
        destination=PublishingDestination.WORDPRESS,
    )

    verifier = WordPressConnectionVerifier(
        credential_store=FakeCredentialStore(),
        http_client=FakeWordPressHttpClient(),
    )

    result = verifier.verify(account)

    assert result.status == ConnectionStatus.ERROR
    assert result.is_connected is False
    assert "incomplete" in result.message


@pytest.mark.parametrize("status_code", [401, 403])
def test_wordpress_verifier_rejects_invalid_credentials(
    status_code: int,
) -> None:
    account = Account(
        name="My WordPress Site",
        destination=PublishingDestination.WORDPRESS,
    )

    credential_store = FakeCredentialStore()
    credential_store.save(
        WordPressCredentialKeys.application_password(account),
        "test-application-password",
    )

    verifier = WordPressConnectionVerifier(
        credential_store=credential_store,
        http_client=FakeWordPressHttpClient(status_code=status_code),
    )

    result = verifier.verify(
        account,
        WordPressConnectionConfig(
            site_url="https://example.com",
            username="admin",
        ),
    )

    assert result.status == ConnectionStatus.INVALID_CREDENTIALS
    assert result.is_connected is False
    assert "authentication was rejected" in result.message


@pytest.mark.parametrize("status_code", [404, 500, 503])
def test_wordpress_verifier_reports_unexpected_http_status(
    status_code: int,
) -> None:
    account = Account(
        name="My WordPress Site",
        destination=PublishingDestination.WORDPRESS,
    )

    credential_store = FakeCredentialStore()
    credential_store.save(
        WordPressCredentialKeys.application_password(account),
        "test-application-password",
    )

    verifier = WordPressConnectionVerifier(
        credential_store=credential_store,
        http_client=FakeWordPressHttpClient(status_code=status_code),
    )

    result = verifier.verify(
        account,
        WordPressConnectionConfig(
            site_url="https://example.com",
            username="admin",
        ),
    )

    assert result.status == ConnectionStatus.ERROR
    assert result.is_connected is False
    assert str(status_code) in result.message


class FailingWordPressHttpClient(WordPressHttpClient):
    """Simulate a WordPress website that cannot be reached."""

    def get_authenticated_user(
        self,
        site_url: str,
        username: str,
        application_password: str,
    ) -> WordPressHttpResponse:
        raise URLError("Connection refused")


def test_wordpress_verifier_reports_unreachable_site() -> None:
    account = Account(
        name="My WordPress Site",
        destination=PublishingDestination.WORDPRESS,
    )

    credential_store = FakeCredentialStore()
    credential_store.save(
        WordPressCredentialKeys.application_password(account),
        "test-application-password",
    )

    verifier = WordPressConnectionVerifier(
        credential_store=credential_store,
        http_client=FailingWordPressHttpClient(),
    )

    result = verifier.verify(
        account,
        WordPressConnectionConfig(
            site_url="https://example.com",
            username="admin",
        ),
    )

    assert result.status == ConnectionStatus.UNREACHABLE
    assert result.is_connected is False
    assert "Unable to reach" in result.message


def test_wordpress_verifier_uses_saved_account_configuration() -> None:
    """Verify WordPress using configuration stored in the account."""
    account = Account(
        name="My WordPress Site",
        destination=PublishingDestination.WORDPRESS,
        wordpress_config=WordPressConnectionConfig(
            site_url="https://example.com",
            username="admin",
        ),
    )

    credential_store = FakeCredentialStore()
    credential_store.save(
        WordPressCredentialKeys.application_password(account),
        "test-application-password",
    )

    http_client = Mock(spec=WordPressHttpClient)
    http_client.get_authenticated_user.return_value = WordPressHttpResponse(
        status_code=200,
    )

    verifier = WordPressConnectionVerifier(
        credential_store=credential_store,
        http_client=http_client,
    )

    # No separate WordPressConnectionConfig argument.
    result = verifier.verify(account)

    assert result.status == ConnectionStatus.CONNECTED
    assert result.is_connected is True

    http_client.get_authenticated_user.assert_called_once_with(
        site_url="https://example.com",
        username="admin",
        application_password="test-application-password",
    )

@pytest.mark.parametrize(
    "site_url",
    [
        "https://example.com:invalid",
        "https://example.com:0",
        "https://example.com:65536",
        "https://example.com/wp-json",
        "https://example.com/path/%252e%252e/other",
        "https://example.com?token=secret",
        "https://example.com#fragment",
        "https://example.com?",
        "https://example.com#",
        "https://exam%70le.com",
        "https://example.com/%00blog",
        "https://example.com/blog%GG",
        "https://[::1",
    ],
)
def test_wordpress_verifier_rejects_unsafe_site_urls(
    site_url: str,
) -> None:
    account = Account(
        name="My WordPress Site",
        destination=PublishingDestination.WORDPRESS,
    )

    credential_store = Mock(spec=CredentialStore)
    credential_store.get.return_value = "test-application-password"

    http_client = Mock(spec=WordPressHttpClient)
    http_client.get_authenticated_user.return_value = (
        WordPressHttpResponse(status_code=200)
    )

    verifier = WordPressConnectionVerifier(
        credential_store=credential_store,
        http_client=http_client,
    )

    result = verifier.verify(
        account,
        WordPressConnectionConfig(
            site_url=site_url,
            username="admin",
        ),
    )

    assert result.status == ConnectionStatus.ERROR
    assert result.is_connected is False
    assert result.message == (
        "A valid HTTPS WordPress site URL is required."
    )

    credential_store.get.assert_not_called()
    http_client.get_authenticated_user.assert_not_called()