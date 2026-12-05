from pathlib import Path
from threading import RLock

from socialflow.modules.posts.models.publication_id import PublicationId
from socialflow.modules.posts.repositories.publication_repository import (
    PublicationRepository,
)
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.publication import Publication


class InMemoryPublicationRepository(PublicationRepository):
    """Store publication history in memory."""

    def __init__(self) -> None:
        self._publications: list[Publication] = []
        self._lock = RLock()

    def add(self, publication: Publication) -> None:
        """Store a publication with a unique publication ID."""
        with self._lock:
            if any(
                    existing.id == publication.id
                    for existing in self._publications
            ):
                raise ValueError("Duplicate publication ID.")

            self._publications.append(publication)

    def recent_for_account(
        self,
        account: Account,
        limit: int = 5,
    ) -> tuple[Publication, ...]:
        """Return the most recent publications for an account."""
        if limit < 0:
            raise ValueError("History limit must not be negative.")

        with self._lock:
            snapshot = tuple(self._publications)

        publications = (
            publication
            for publication in snapshot
            if self._matches_account(
                publication.account,
                account,
            )
        )

        ordered = sorted(
            publications,
            key=lambda publication: publication.published_at,
            reverse=True,
        )

        return tuple(ordered[:limit])

    def missing_images_for_publication(
            self,
            publication_id: PublicationId,
    ) -> tuple[Path, ...]:
        """Return missing image paths for a stored publication."""
        with self._lock:
            snapshot = tuple(self._publications)

        for publication in snapshot:
            if publication.id == publication_id:
                return tuple(
                    image.path
                    for image in publication.post.images
                    if not image.path.is_file()
                )

        return ()