"""Composition of persistent application storage."""

from dataclasses import dataclass

from socialflow.modules.posts.services.list_recent_publications import (
    ListRecentPublications,
)
from socialflow.modules.accounts.repositories.json_account_repository import (
    JsonAccountRepository,
)
from socialflow.modules.posts.repositories.json_publication_repository import (
    JsonPublicationRepository,
)
from socialflow.infrastructure.storage.app_paths import AppPaths
from socialflow.infrastructure.time.system_clock import SystemClock
from socialflow.modules.posts.repositories.publication_history_startup_error import (
    PublicationHistoryStartupError,
)


@dataclass(frozen=True, slots=True)
class StorageComposition:
    """Persistent repositories and related services."""

    account_repository: JsonAccountRepository
    publication_repository: JsonPublicationRepository
    list_recent_publications: ListRecentPublications
    clock: SystemClock


def build_storage_composition(
    paths: AppPaths,
) -> StorageComposition:
    """Construct storage and migrate publication history."""
    # Persistent application storage.
    account_repository = JsonAccountRepository(
        paths.accounts_file
    )

    publication_repository = JsonPublicationRepository(
        paths.publications_file,
        account_repository=account_repository,
    )
    try:
        publication_repository.migrate_legacy_records()
    except (ValueError, OSError) as error:
        raise PublicationHistoryStartupError() from error

    list_recent_publications = ListRecentPublications(
        publication_repository
    )

    clock = SystemClock()

    return StorageComposition(
        account_repository=account_repository,
        publication_repository=publication_repository,
        list_recent_publications=list_recent_publications,
        clock=clock,
    )
