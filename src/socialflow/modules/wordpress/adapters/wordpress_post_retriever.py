from socialflow.modules.wordpress.models.wordpress_post import (
    WordPressPost,
)
from socialflow.modules.wordpress.api.wordpress_post_read_client import (
    WordPressPostReadClient,
)
from socialflow.modules.wordpress.mappers.wordpress_post_parser import (
    WordPressPostParser,
)


class WordPressPostRetriever:
    """Retrieve and parse recent WordPress posts."""

    def __init__(
        self,
        client: WordPressPostReadClient,
        parser: WordPressPostParser,
    ) -> None:
        self._client = client
        self._parser = parser

    def list_trashed_posts(
        self,
        site_url: str,
        username: str,
        application_password: str,
        limit: int = 50,
    ) -> tuple[WordPressPost, ...]:
        """Retrieve and parse trashed WordPress posts."""
        raw_posts = self._client.list_trashed_posts(
            site_url=site_url,
            username=username,
            application_password=application_password,
            limit=limit,
        )

        return tuple(
            self._parser.parse(post)
            for post in raw_posts
        )

    def list_recent_posts(
        self,
        site_url: str,
        username: str,
        application_password: str,
        limit: int = 5,
    ) -> tuple[WordPressPost, ...]:
        """Return recent WordPress posts as typed models."""
        raw_posts = self._client.list_recent_posts(
            site_url=site_url,
            username=username,
            application_password=application_password,
            limit=limit,
        )

        return tuple(
            self._parser.parse(post)
            for post in raw_posts
        )