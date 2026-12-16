from abc import ABC, abstractmethod


class WordPressPostReadClient(ABC):
    """Contract for retrieving WordPress posts."""

    @abstractmethod
    def list_recent_posts(
            self,
            site_url: str,
            username: str,
            application_password: str,
            limit: int = 5,
    ) -> list[dict]:
        """Retrieve recent WordPress posts, newest first."""

    @abstractmethod
    def list_trashed_posts(
            self,
            site_url: str,
            username: str,
            application_password: str,
            limit: int = 50,
    ) -> list[dict]:
        """Retrieve WordPress posts currently in Trash."""
