from abc import ABC, abstractmethod
from pathlib import Path

from socialflow.modules.wordpress.models.wordpress_media import (
    WordPressMedia,
)


class WordPressMediaClient(ABC):
    """Contract for WordPress media operations."""

    @abstractmethod
    def list_media(
        self,
        site_url: str,
        username: str,
        application_password: str,
        limit: int = 50,
    ) -> list[dict]:
        """Retrieve recent WordPress media library items."""

    @abstractmethod
    def upload_media(
            self,
            site_url: str,
            username: str,
            application_password: str,
            image_path: Path,
    ) -> WordPressMedia:
        """Upload an image and return its WordPress media information."""

    @abstractmethod
    def delete_media(
            self,
            site_url: str,
            username: str,
            application_password: str,
            media_id: int,
    ) -> None:
        """Permanently delete an uploaded WordPress media item."""
