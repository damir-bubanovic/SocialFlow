from abc import ABC, abstractmethod


class WordPressPostWriteClient(ABC):
    """Contract for creating and updating WordPress posts."""

    @abstractmethod
    def create_post(
            self,
            site_url: str,
            username: str,
            application_password: str,
            content: str,
            tags: tuple[int, ...] = (),
            title: str = "",
            categories: tuple[int, ...] = (),
    ) -> int:
        """Return the HTTP status code from the create-post request."""

    @abstractmethod
    def update_post(
            self,
            site_url: str,
            username: str,
            application_password: str,
            post_id: int,
            content: str,
            tags: tuple[int, ...] | None = None,
            featured_media_id: int | None = None,
            status: str | None = None,
            excerpt: str | None = None,
            title: str | None = None,
            categories: tuple[int, ...] | None = None,
    ) -> int:
        """Update post content and optional WordPress metadata."""
