"""Immutable configuration snapshot for a publishing operation."""

from dataclasses import dataclass

from socialflow.modules.posts.services.publisher_router import (
    PublisherRouter,
)


@dataclass(frozen=True, slots=True)
class PublicationOperationSnapshot:
    """Capture routing and dependency configuration for one operation."""

    publisher_router: PublisherRouter
    facebook_assisted_instagram: bool
