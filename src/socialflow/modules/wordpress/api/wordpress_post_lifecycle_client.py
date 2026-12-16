from abc import ABC, abstractmethod


class WordPressPostLifecycleClient(ABC):
    """Contract for trashing and restoring WordPress posts."""

    @abstractmethod
    def trash_post(
            self,
            site_url: str,
            username: str,
            application_password: str,
            post_id: int,
    ) -> int:
        """Move a WordPress post to Trash and return the HTTP status."""

    @abstractmethod
    def restore_post(
            self,
            site_url: str,
            username: str,
            application_password: str,
            post_id: int,
    ) -> int:
        """Restore a trashed WordPress post as a draft."""
