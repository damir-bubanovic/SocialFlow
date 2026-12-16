"""PublishPost history tests."""

from datetime import datetime
from uuid import UUID
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.services.publisher_router import PublisherRouter
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.models.publication_id import PublicationId
from socialflow.modules.posts.models.publish_request import PublishRequest
from socialflow.modules.posts.repositories.in_memory_publication_repository import (
    InMemoryPublicationRepository,
)

from tests.modules.posts.services.publish_post_helpers import (
    FailingPublisher,
    FixedClock,
    RecordingPublisher,
    create_publication_id_generator,
)


def test_successful_remote_publish_preserves_persistence_failure(
    caplog,
) -> None:
    """A history write failure must not turn a published post into a failure."""

    class FailingPublicationRepository(InMemoryPublicationRepository):
        def add(self, publication) -> None:
            raise OSError("Publication history storage failed.")

    publisher = RecordingPublisher()

    router = PublisherRouter(
        {
            PublishingDestination.FACEBOOK: publisher,
        }
    )

    repository = FailingPublicationRepository()

    service = PublishPost(
        publisher_router=router,
        publication_id_generator=create_publication_id_generator(),
        publication_repository=repository,
        clock=FixedClock(datetime(2026, 10, 5, 21, 0)),
    )

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    post = Post(
        text="Publishing succeeded remotely",
        language=Language.ENGLISH,
    )

    request = PublishRequest(
        post=post,
        accounts=(account,),
    )

    results = service.execute(request)

    assert len(publisher.published_posts) == 1
    assert publisher.published_posts[0].source is post

    assert len(results) == 1
    assert results[0].account is account
    assert results[0].succeeded
    assert results[0].error is None

    assert isinstance(results[0].persistence_error, OSError)
    assert str(results[0].persistence_error) == (
        "Publication history storage failed."
    )

    assert "Publication history persistence failed" in caplog.text
    assert "OSError" in caplog.text

    assert "Publication history storage failed." not in caplog.text
    assert account.name not in caplog.text
    assert str(account.id.value) not in caplog.text
    assert "Traceback" not in caplog.text

    assert all(
        record.exc_info is None
        for record in caplog.records
    )

    assert repository.recent_for_account(account) == ()


def test_publish_post_records_successful_publication() -> None:
    publisher = RecordingPublisher()

    router = PublisherRouter(
        {
            PublishingDestination.FACEBOOK: publisher,
        }
    )

    repository = InMemoryPublicationRepository()
    published_at = datetime(2026, 10, 5, 21, 0)

    service = PublishPost(
        publisher_router=router,
        publication_id_generator=create_publication_id_generator(),
        publication_repository=repository,
        clock=FixedClock(published_at),
    )

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    post = Post(
        text="Hello from SocialFlow",
        language=Language.ENGLISH,
    )

    request = PublishRequest(
        post=post,
        accounts=(account,),
    )

    service.execute(request)

    publications = repository.recent_for_account(account)

    assert len(publications) == 1
    assert publications[0].id == PublicationId(
        UUID("12345678-1234-5678-1234-567812345678")
    )
    assert publications[0].account is account
    assert publications[0].post is post
    assert publications[0].published_at == published_at


def test_publish_post_does_not_record_failed_publication() -> None:
    publisher = FailingPublisher()

    router = PublisherRouter(
        {
            PublishingDestination.FACEBOOK: publisher,
        }
    )

    repository = InMemoryPublicationRepository()
    published_at = datetime(2026, 10, 5, 21, 0)

    service = PublishPost(
        publisher_router=router,
        publication_id_generator=create_publication_id_generator(),
        publication_repository=repository,
        clock=FixedClock(published_at),
    )

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    post = Post(
        text="Hello from SocialFlow",
        language=Language.ENGLISH,
    )

    request = PublishRequest(
        post=post,
        accounts=(account,),
    )

    results = service.execute(request)

    assert len(results) == 1
    assert not results[0].succeeded
    assert repository.recent_for_account(account) == ()


def test_publish_post_records_only_successful_destinations() -> None:
    facebook_publisher = FailingPublisher()
    wordpress_publisher = RecordingPublisher()

    router = PublisherRouter(
        {
            PublishingDestination.FACEBOOK: facebook_publisher,
            PublishingDestination.WORDPRESS: wordpress_publisher,
        }
    )

    repository = InMemoryPublicationRepository()
    published_at = datetime(2026, 10, 5, 21, 0)

    service = PublishPost(
        publisher_router=router,
        publication_id_generator=create_publication_id_generator(),
        publication_repository=repository,
        clock=FixedClock(published_at),
    )

    facebook_account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    wordpress_account = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    post = Post(
        text="Hello from SocialFlow",
        language=Language.ENGLISH,
    )

    request = PublishRequest(
        post=post,
        accounts=(
            facebook_account,
            wordpress_account,
        ),
    )

    results = service.execute(request)

    assert len(results) == 2

    assert not results[0].succeeded
    assert results[1].succeeded

    assert repository.recent_for_account(
        facebook_account
    ) == ()

    wordpress_publications = repository.recent_for_account(
        wordpress_account
    )

    assert len(wordpress_publications) == 1
    assert wordpress_publications[0].account is wordpress_account
    assert wordpress_publications[0].post is post
    assert wordpress_publications[0].published_at == published_at
