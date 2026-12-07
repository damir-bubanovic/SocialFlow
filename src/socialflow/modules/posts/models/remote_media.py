from dataclasses import dataclass

from socialflow.core.destination import (
    PublishingDestination,
)
from socialflow.core.https_media_url_validator import (
    validate_https_media_url,
)


@dataclass(frozen=True, slots=True)
class RemoteMedia:
    """An image stored in a connected platform's media library."""

    remote_id: int
    destination: PublishingDestination
    source_url: str
    title: str
    thumbnail_url: str | None = None

    def __post_init__(self) -> None:
        if type(self.remote_id) is not int or self.remote_id <= 0:
            raise ValueError(
                "Remote media ID must be a positive integer."
            )

        if not isinstance(self.destination, PublishingDestination):
            raise ValueError("Invalid publishing destination.")

        self._validate_url(self.source_url, "Source URL")

        if not isinstance(self.title, str):
            raise ValueError("Media title must be a string.")

        if self.thumbnail_url is not None:
            self._validate_url(
                self.thumbnail_url,
                "Thumbnail URL",
            )

    @staticmethod
    def _validate_url(value: str, label: str) -> None:
        try:
            validate_https_media_url(value)
        except ValueError:
            raise ValueError(
                f"{label} must be an HTTPS URL."
            ) from None