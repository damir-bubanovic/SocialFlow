"""Composition of shared credential storage and services."""

from dataclasses import dataclass

from socialflow.modules.accounts.services.save_wordpress_credentials import (
    SaveWordPressCredentials,
)
from socialflow.infrastructure.credentials.keyring_credential_store import (
    KeyringCredentialStore,
)
from socialflow.application.credentials.revision_tracking_credential_store import (
    RevisionTrackingCredentialStore,
)
from socialflow.modules.accounts.services.delete_wordpress_credentials import (
    DeleteWordPressCredentials,
)
from socialflow.modules.accounts.services.get_wordpress_credentials import (
    GetWordPressCredentials,
)
from socialflow.modules.accounts.services.save_facebook_credentials import (
    SaveFacebookCredentials,
)
from socialflow.modules.accounts.services.get_facebook_credentials import (
    GetFacebookCredentials,
)
from socialflow.modules.accounts.services.save_instagram_credentials import (
    SaveInstagramCredentials,
)
from socialflow.modules.accounts.services.get_instagram_credentials import (
    GetInstagramCredentials,
)
from socialflow.modules.accounts.services.delete_instagram_credentials import (
    DeleteInstagramCredentials,
)
from socialflow.modules.accounts.services.delete_facebook_credentials import (
    DeleteFacebookCredentials,
)
from socialflow.application.credentials.pending_cleanup_guarded_credential_store import (
    PendingCleanupGuardedCredentialStore,
)
from socialflow.modules.accounts.repositories.json_pending_credential_cleanup_repository import (
    JsonPendingCredentialCleanupRepository,
)


@dataclass(frozen=True, slots=True)
class CredentialComposition:
    """Credential dependencies shared by application features."""

    credential_store: RevisionTrackingCredentialStore
    save_wordpress_credentials: SaveWordPressCredentials
    get_wordpress_credentials: GetWordPressCredentials
    delete_wordpress_credentials: DeleteWordPressCredentials
    save_facebook_credentials: SaveFacebookCredentials
    get_facebook_credentials: GetFacebookCredentials
    delete_facebook_credentials: DeleteFacebookCredentials
    save_instagram_credentials: SaveInstagramCredentials
    get_instagram_credentials: GetInstagramCredentials
    delete_instagram_credentials: DeleteInstagramCredentials


def build_credential_composition(
    cleanup_repository: JsonPendingCredentialCleanupRepository,
) -> CredentialComposition:
    """Construct credential services using one shared store."""
    # Shared secure credential storage with mutation tracking.
    credential_store = RevisionTrackingCredentialStore(
        credential_store=KeyringCredentialStore(),
    )

    guarded_credential_store = PendingCleanupGuardedCredentialStore(
        credential_store=credential_store,
        cleanup_repository=cleanup_repository,
    )

    save_wordpress_credentials = SaveWordPressCredentials(
        credential_store=guarded_credential_store,
    )
    get_wordpress_credentials = GetWordPressCredentials(
        credential_store=credential_store,
    )
    delete_wordpress_credentials = DeleteWordPressCredentials(
        credential_store=credential_store,
    )
    # Facebook Page credentials use the existing shared keyring store.
    save_facebook_credentials = SaveFacebookCredentials(
        credential_store=guarded_credential_store,
    )
    get_facebook_credentials = GetFacebookCredentials(
        credential_store=credential_store,
    )
    delete_facebook_credentials = DeleteFacebookCredentials(
        credential_store=credential_store,
    )

    # Instagram credentials use the shared secure keyring.
    # Writes are guarded by the pending-cleanup journal.
    save_instagram_credentials = SaveInstagramCredentials(
        credential_store=guarded_credential_store,
    )
    get_instagram_credentials = GetInstagramCredentials(
        credential_store=credential_store,
    )
    delete_instagram_credentials = DeleteInstagramCredentials(
        credential_store=credential_store,
    )

    return CredentialComposition(
        credential_store=credential_store,
        save_wordpress_credentials=save_wordpress_credentials,
        get_wordpress_credentials=get_wordpress_credentials,
        delete_wordpress_credentials=delete_wordpress_credentials,
        save_facebook_credentials=save_facebook_credentials,
        get_facebook_credentials=get_facebook_credentials,
        delete_facebook_credentials=delete_facebook_credentials,
        save_instagram_credentials=save_instagram_credentials,
        get_instagram_credentials=get_instagram_credentials,
        delete_instagram_credentials=delete_instagram_credentials,
    )
