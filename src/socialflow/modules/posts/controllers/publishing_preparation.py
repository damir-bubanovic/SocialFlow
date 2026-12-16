from typing import Protocol

from socialflow.modules.posts.models.publish_request import PublishRequest


class PublishingPreparation(Protocol):
    """Preparation behavior required by the publishing workflow."""

    @property
    def is_shutting_down(self) -> bool:
        """Return whether preparation shutdown has begun."""
        ...

    @property
    def has_pending_request(self) -> bool:
        """Return whether a publication is awaiting preparation."""
        ...

    @property
    def is_preparing(self) -> bool:
        """Return whether preparation is active."""
        ...

    @property
    def is_creating(self) -> bool:
        """Return whether approved creation is active."""
        ...

    def begin(self, request: PublishRequest) -> None:
        """Prepare the request before publishing."""
        ...
