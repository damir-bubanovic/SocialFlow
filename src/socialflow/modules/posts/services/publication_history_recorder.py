"""Record successful publications in local history."""

import logging

from socialflow.application.time.clock import Clock
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.models.publication import Publication
from socialflow.modules.posts.repositories.publication_repository import (
    PublicationRepository,
)
from socialflow.modules.posts.services.publication_id_generator import (
    PublicationIdGenerator,
)
from socialflow.infrastructure.diagnostic_formatter import (
    DiagnosticFormatter,
)


class PublicationHistoryRecorder:
    """Persist successful publications without changing remote outcomes."""

    @staticmethod
    def record(
        *,
        account: Account,
        post: Post,
        publication_repository: PublicationRepository | None,
        publication_id_generator: PublicationIdGenerator,
        clock: Clock | None,
        logger: logging.Logger,
    ) -> Exception | None:
        """Return a persistence error without invalidating publication."""
        persistence_error: Exception | None = None

        if (
            publication_repository is not None
            and clock is not None
        ):
            try:
                publication_repository.add(
                    Publication(
                        id=publication_id_generator.generate(),
                        account=account,
                        post=post,
                        published_at=clock.now(),
                    )
                )
            except Exception as error:
                persistence_error = error

                logger.error(
                    "Publication history persistence failed "
                    "for destination %s: %s",
                    account.destination,
                    DiagnosticFormatter.format(error),
                )

        return persistence_error
