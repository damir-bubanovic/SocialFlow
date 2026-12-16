"""Shared test helpers for PublishPost workflows."""

from datetime import datetime
from uuid import UUID
from PIL import Image
from socialflow.modules.posts.services.prepared_post import PreparedPost
from socialflow.modules.posts.services.publication_id_generator import (
    PublicationIdGenerator,
)
from socialflow.modules.posts.services.publisher import Publisher
from socialflow.application.time.clock import Clock
from socialflow.modules.posts.models.publication_id import PublicationId


class RecordingPublisher(Publisher):
    """Test publisher that records published posts."""

    def __init__(self) -> None:
        self.published_posts: list[PreparedPost] = []

    def publish(self, post: PreparedPost) -> None:
        self.published_posts.append(post)


class FailingPublisher(Publisher):
    """Test publisher that fails while publishing."""

    def publish(self, post: PreparedPost) -> None:
        raise RuntimeError("Publishing failed.")


class ConnectionFailingPublisher(Publisher):
    """Simulate a platform connection failure."""

    def publish(self, post: PreparedPost) -> None:
        raise ConnectionError("Platform connection lost.")


class InspectingPublisher(Publisher):
    """Test publisher that inspects prepared images while publishing."""

    def __init__(self) -> None:
        self.image_existed_during_publish = False
        self.image_size: tuple[int, int] | None = None
        self.image_format: str | None = None

    def publish(self, post: PreparedPost) -> None:
        prepared_image = post.images[0]

        self.image_existed_during_publish = (
            prepared_image.path.is_file()
        )

        with Image.open(prepared_image.path) as image:
            self.image_size = image.size
            self.image_format = image.format


class FixedClock(Clock):
    """Test clock returning a fixed date and time."""

    def __init__(self, current: datetime) -> None:
        self._current = current

    def now(self) -> datetime:
        return self._current


class FixedPublicationIdGenerator(PublicationIdGenerator):
    """Return a fixed publication ID for tests."""

    def __init__(self, publication_id: PublicationId) -> None:
        self._publication_id = publication_id

    def generate(self) -> PublicationId:
        return self._publication_id


def create_publication_id_generator() -> FixedPublicationIdGenerator:
    """Create a deterministic publication ID generator for tests."""
    return FixedPublicationIdGenerator(
        PublicationId(
            UUID("12345678-1234-5678-1234-567812345678")
        )
    )
