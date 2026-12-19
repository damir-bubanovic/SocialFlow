"""Composition of provider clients and connection services."""

from dataclasses import dataclass

from socialflow.modules.wordpress.auth.wordpress_connection_verifier_factory import (
    WordPressConnectionVerifierFactory,
)
from socialflow.modules.facebook.api.facebook_graph_client import (
    FacebookGraphClient,
)
from socialflow.modules.facebook.auth.facebook_connection_verifier import (
    FacebookConnectionVerifier,
)
from socialflow.modules.instagram.api.instagram_graph_client import (
    InstagramGraphClient,
)
from socialflow.modules.instagram.auth.instagram_connection_verifier import (
    InstagramConnectionVerifier,
)
from socialflow.modules.instagram.services.instagram_account_discovery_service import (
    InstagramAccountDiscoveryService,
)
from socialflow.modules.facebook.services.facebook_page_discovery_service import (
    FacebookPageDiscoveryService,
)
from socialflow.modules.facebook.services.facebook_publishing_service import (
    FacebookPublishingService,
)
from socialflow.modules.wordpress.auth.wordpress_connection_verifier import WordPressConnectionVerifier
from socialflow.application.credentials.revision_tracking_credential_store import (
    RevisionTrackingCredentialStore,
)


@dataclass(frozen=True, slots=True)
class ProviderComposition:
    """Shared provider clients and services."""

    facebook_page_discovery_service: FacebookPageDiscoveryService
    facebook_publishing_service: FacebookPublishingService
    wordpress_connection_verifier: WordPressConnectionVerifier
    facebook_connection_verifier: FacebookConnectionVerifier
    instagram_graph_client: InstagramGraphClient
    instagram_connection_verifier: InstagramConnectionVerifier
    instagram_account_discovery_service: InstagramAccountDiscoveryService


def build_provider_composition(
    credential_store: RevisionTrackingCredentialStore,
) -> ProviderComposition:
    """Construct provider clients and verification services."""
    # Facebook Graph API services.
    facebook_graph_client = FacebookGraphClient(
        api_version="v24.0",
    )

    facebook_page_discovery_service = FacebookPageDiscoveryService(
        client=facebook_graph_client,
    )
    facebook_publishing_service = FacebookPublishingService(
        client=facebook_graph_client,
    )

    wordpress_connection_verifier = (
        WordPressConnectionVerifierFactory.create(
            credential_store=credential_store,
        )
    )

    facebook_connection_verifier = FacebookConnectionVerifier(
        credential_store=credential_store,
        graph_client=facebook_graph_client,
    )

    # Instagram Graph API connection verification.
    instagram_graph_client = InstagramGraphClient(
        api_version="v24.0",
    )

    instagram_connection_verifier = InstagramConnectionVerifier(
        credential_store=credential_store,
        graph_client=instagram_graph_client,
    )

    instagram_account_discovery_service = (
        InstagramAccountDiscoveryService(
            client=instagram_graph_client,
        )
    )

    return ProviderComposition(
        facebook_page_discovery_service=facebook_page_discovery_service,
        facebook_publishing_service=facebook_publishing_service,
        wordpress_connection_verifier=wordpress_connection_verifier,
        facebook_connection_verifier=facebook_connection_verifier,
        instagram_graph_client=instagram_graph_client,
        instagram_connection_verifier=instagram_connection_verifier,
        instagram_account_discovery_service=(
            instagram_account_discovery_service
        ),
    )
