from abc import ABC, abstractmethod
from pathlib import Path

from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.publication import Publication
from socialflow.modules.posts.models.publication_id import PublicationId


class PublicationRepository(ABC):
    """Storage interface for publication history."""
    @staticmethod
    def _matches_account(
        stored_account: Account,
        requested_account: Account,
    ) -> bool:
        """Match stable account IDs or unresolved legacy identities."""
        stored_is_legacy = stored_account.id.value.int == 0
        requested_is_legacy = requested_account.id.value.int == 0

        if stored_is_legacy or requested_is_legacy:
            return (
                stored_is_legacy
                and requested_is_legacy
                and stored_account.name == requested_account.name
                and stored_account.destination
                == requested_account.destination
            )

        return stored_account.id == requested_account.id

    @abstractmethod
    def add(self, publication: Publication) -> None:
        """Store a publication."""

    @abstractmethod
    def recent_for_account(
        self,
        account: Account,
        limit: int = 5,
    ) -> tuple[Publication, ...]:
        """Return the most recent publications for an account."""

    @abstractmethod
    def missing_images_for_publication(
        self,
        publication_id: PublicationId,
    ) -> tuple[Path, ...]:
        """Return missing image paths for a publication."""