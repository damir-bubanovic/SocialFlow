"""Shared test helpers for PostsPage workflows."""


from datetime import datetime
from uuid import UUID
from socialflow.modules.accounts.repositories.account_repository import AccountRepository
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.posts.services.errors import PublishingError
from socialflow.modules.posts.services.list_recent_publications import (
    ListRecentPublications,
)
from socialflow.modules.posts.services.publication_id_generator import (
    PublicationIdGenerator,
)
from socialflow.modules.posts.services.prepared_post import PreparedPost
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.services.publisher import Publisher
from socialflow.modules.posts.services.publisher_router import PublisherRouter
from socialflow.modules.posts.services.create_tag import CreateTag
from socialflow.modules.posts.services.list_tags import ListTags
from socialflow.modules.posts.services.null_tag_provider import NullTagProvider
from socialflow.modules.posts.services.tag_provider import TagProvider
from socialflow.application.time.clock import Clock
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.models.tag import Tag
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.models.publication import Publication
from socialflow.modules.posts.models.publication_id import PublicationId
from socialflow.modules.posts.repositories.in_memory_publication_repository import (
    InMemoryPublicationRepository,
)
from socialflow.modules.posts.views.posts_page import PostsPage
from threading import Event


class InMemoryAccountRepository(AccountRepository):
    """Test repository that stores accounts in memory."""

    def __init__(self) -> None:
        self._accounts: list[Account] = []

    def all(self) -> tuple[Account, ...]:
        return tuple(self._accounts)

    def add(self, account: Account) -> None:
        self._accounts.append(account)

    def remove(self, account: Account) -> None:
        self._accounts.remove(account)

    def update(self, current: Account, updated: Account) -> None:
        index = self._accounts.index(current)
        self._accounts[index] = updated


class RecordingPublisher(Publisher):
    """Test publisher that records published posts."""

    def __init__(self) -> None:
        self.published_posts: list[PreparedPost] = []

    def publish(self, post: PreparedPost) -> None:
        self.published_posts.append(post)


class PublishButtonStateRecordingPublisher(Publisher):
    """Publisher that pauses until the test releases it."""

    def __init__(self) -> None:
        self.started = Event()
        self.release = Event()
        self.publish_count = 0

    def publish(self, post: PreparedPost) -> None:
        self.publish_count += 1
        self.started.set()
        if not self.release.wait(timeout=5):
            raise PublishingError("Test publisher timed out.")


class FailingPublisher(Publisher):
    """Test publisher that always fails."""

    def __init__(self) -> None:
        self.publish_count = 0

    def publish(self, post: PreparedPost) -> None:
        self.publish_count += 1
        raise PublishingError("Publishing failed.")


class FailOncePublisher(Publisher):
    """Fail on the first attempt and succeed on subsequent attempts."""

    def __init__(self) -> None:
        self.publish_count = 0

    def publish(self, post: PreparedPost) -> None:
        self.publish_count += 1

        if self.publish_count == 1:
            raise PublishingError("Temporary publishing failure.")


class AccountTagProvider(TagProvider):
    """Test provider that stores tags for specific accounts."""

    def __init__(
        self,
        tags_by_account: dict[Account, tuple[Tag, ...]],
    ) -> None:
        self._tags_by_account = dict(tags_by_account)
        self.created_tags: list[tuple[Account, Tag]] = []

    def list_tags(self, account: Account) -> tuple[Tag, ...]:
        return self._tags_by_account.get(account, ())

    def create_tag(
        self,
        account: Account,
        tag: Tag,
    ) -> Tag:
        self.created_tags.append((account, tag))

        current_tags = self._tags_by_account.get(account, ())

        if tag not in current_tags:
            self._tags_by_account[account] = (
                *current_tags,
                tag,
            )

        return tag


class FixedClock(Clock):
    """Clock that always returns the same time."""

    def __init__(self, current_time: datetime) -> None:
        self._current_time = current_time

    def now(self) -> datetime:
        return self._current_time


class SequentialPublicationIdGenerator(PublicationIdGenerator):
    """Generate deterministic publication IDs for tests."""

    def __init__(self) -> None:
        self._next_value = 1

    def generate(self) -> PublicationId:
        publication_id = PublicationId(UUID(int=self._next_value))
        self._next_value += 1
        return publication_id


def create_publication_id_generator(
) -> SequentialPublicationIdGenerator:
    """Create a deterministic publication ID generator for tests."""
    return SequentialPublicationIdGenerator()


def create_tag_services() -> tuple[ListTags, CreateTag]:
    """Create tag services for PostsPage tests."""
    provider = NullTagProvider()

    return (
        ListTags(provider),
        CreateTag(provider),
    )


def create_list_recent_publications() -> ListRecentPublications:
    """Create an isolated recent-publications service."""
    return ListRecentPublications(
        InMemoryPublicationRepository()
    )


def create_posts_page() -> PostsPage:
    """Create a PostsPage with standard test dependencies."""
    repository = InMemoryAccountRepository()
    repository.add(
        Account(
            name="Main Facebook",
            destination=PublishingDestination.FACEBOOK,
        )
    )

    publisher = RecordingPublisher()
    router = PublisherRouter(
        {
            PublishingDestination.FACEBOOK: publisher,
        }
    )

    list_tags, create_tag = create_tag_services()

    return PostsPage(
        publish_post=PublishPost(
            publisher_router=router,
            publication_id_generator=create_publication_id_generator(),
        ),
        list_accounts=ListAccounts(repository),
        list_tags=list_tags,
        create_tag=create_tag,
        list_recent_publications=create_list_recent_publications(),
    )


def create_publication(
    account: Account,
    text: str,
    published_at: datetime | None = None,
    publication_id: UUID | None = None,
) -> Publication:
    """Create a publication for PostsPage history tests."""
    return Publication(
        id=PublicationId(
            publication_id
            or UUID("12345678-1234-5678-1234-567812345678")
        ),
        account=account,
        post=Post(
            text=text,
            language=Language.ENGLISH,
        ),
        published_at=published_at
        or datetime(2026, 10, 6, 0, 0),
    )
