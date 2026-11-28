from abc import ABC, abstractmethod

from socialflow.modules.posts.services.prepared_post import PreparedPost


class Publisher(ABC):
    """Contract for publishing prepared SocialFlow posts."""

    @abstractmethod
    def publish(self, post: PreparedPost) -> object | None:
        """Publish a prepared post and optionally return a publication receipt."""