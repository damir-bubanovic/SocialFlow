"""PublishPost failure isolation tests."""

from datetime import datetime
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.services.publisher import Publisher
from socialflow.modules.posts.services.publisher_router import PublisherRouter
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.models.publish_request import PublishRequest
from socialflow.modules.posts.repositories.in_memory_publication_repository import (
    InMemoryPublicationRepository,
)

from tests.modules.posts.services.publish_post_helpers import (
    ConnectionFailingPublisher,
    FailingPublisher,
    FixedClock,
    RecordingPublisher,
    create_publication_id_generator,
)


def test_publish_failure_logs_safe_diagnostic_information(
    caplog,
) -> None:
    """Log failure context without exposing raw exception messages."""
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    router = PublisherRouter(
        {
            PublishingDestination.FACEBOOK: ConnectionFailingPublisher(),
        }
    )

    service = PublishPost(
        publisher_router=router,
        publication_id_generator=create_publication_id_generator(),
    )

    request = PublishRequest(
        post=Post(
            text="Confidential draft content",
            language=Language.ENGLISH,
        ),
        accounts=(account,),
    )

    with caplog.at_level(
        "ERROR",
        logger="socialflow.modules.posts.services.publish_post",
    ):
        results = service.execute(request)

    assert len(results) == 1
    assert not results[0].succeeded
    assert isinstance(results[0].error, ConnectionError)

    assert "Main Facebook" not in caplog.text
    assert "ConnectionError" in caplog.text

    assert all(
        record.exc_info is None
        for record in caplog.records
    )

    assert "Confidential draft content" not in caplog.text
    assert "Platform connection lost." not in caplog.text


def test_connection_failure_does_not_stop_other_accounts() -> None:
    """A connection failure must not prevent other accounts publishing."""
    facebook_publisher = ConnectionFailingPublisher()
    wordpress_publisher = RecordingPublisher()

    router = PublisherRouter(
        {
            PublishingDestination.FACEBOOK: facebook_publisher,
            PublishingDestination.WORDPRESS: wordpress_publisher,
        }
    )

    service = PublishPost(
        publisher_router=router,
        publication_id_generator=create_publication_id_generator(),
    )

    post = Post(
        text="Publishing reliability test",
        language=Language.ENGLISH,
    )

    facebook = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    wordpress = Account(
        name="Main Website",
        destination=PublishingDestination.WORDPRESS,
    )

    results = service.execute(
        PublishRequest(
            post=post,
            accounts=(facebook, wordpress),
        )
    )

    assert len(results) == 2

    assert results[0].account == facebook
    assert not results[0].succeeded
    assert isinstance(results[0].error, ConnectionError)
    assert str(results[0].error) == "Platform connection lost."

    assert results[1].account == wordpress
    assert results[1].succeeded
    assert results[1].error is None

    assert len(wordpress_publisher.published_posts) == 1


def test_publish_post_continues_after_one_destination_fails() -> None:
    failing_publisher = FailingPublisher()
    successful_publisher = RecordingPublisher()

    router = PublisherRouter(
        {
            PublishingDestination.FACEBOOK: failing_publisher,
            PublishingDestination.WORDPRESS: successful_publisher,
        }
    )

    service = PublishPost(
        publisher_router=router,
        publication_id_generator=create_publication_id_generator(),
    )

    post = Post(
        text="Hello from SocialFlow",
        language=Language.ENGLISH,
    )

    facebook_account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    wordpress_account = Account(
        name="Main Website",
        destination=PublishingDestination.WORDPRESS,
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

    assert results[0].account is facebook_account
    assert not results[0].succeeded
    assert isinstance(results[0].error, RuntimeError)

    assert results[1].account is wordpress_account
    assert results[1].succeeded
    assert results[1].error is None

    assert len(successful_publisher.published_posts) == 1
    assert successful_publisher.published_posts[0].source is post


def test_wordpress_failure_does_not_stop_other_accounts() -> None:
    wordpress_account = Account(
        name="Failing WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    facebook_account = Account(
        name="Working Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    facebook_publisher = RecordingPublisher()

    router = PublisherRouter(
        publishers={
            PublishingDestination.FACEBOOK: facebook_publisher,
        },
        account_factories={
            PublishingDestination.WORDPRESS: (
                lambda _account: FailingPublisher()
            ),
        },
    )

    service = PublishPost(
        publisher_router=router,
        publication_id_generator=create_publication_id_generator(),
    )

    post = Post(
        text="Testing publication failure handling",
        language=Language.ENGLISH,
    )

    results = service.execute(
        PublishRequest(
            post=post,
            accounts=(wordpress_account, facebook_account),
        )
    )

    assert len(results) == 2

    wordpress_result, facebook_result = results

    assert wordpress_result.account is wordpress_account
    assert wordpress_result.succeeded is False
    assert isinstance(wordpress_result.error, RuntimeError)

    assert facebook_result.account is facebook_account
    assert facebook_result.succeeded is True
    assert facebook_result.error is None

    assert len(facebook_publisher.published_posts) == 1
    assert facebook_publisher.published_posts[0].source is post


def test_publisher_resolution_failure_does_not_stop_other_accounts() -> None:
    wordpress_account = Account(
        name="Broken WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    facebook_account = Account(
        name="Working Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    facebook_publisher = RecordingPublisher()

    def failing_wordpress_factory(_account: Account) -> Publisher:
        raise RuntimeError("Unable to create WordPress publisher")

    router = PublisherRouter(
        publishers={
            PublishingDestination.FACEBOOK: facebook_publisher,
        },
        account_factories={
            PublishingDestination.WORDPRESS: failing_wordpress_factory,
        },
    )

    service = PublishPost(
        publisher_router=router,
        publication_id_generator=create_publication_id_generator(),
    )

    post = Post(
        text="Testing publisher resolution failure",
        language=Language.ENGLISH,
    )

    results = service.execute(
        PublishRequest(
            post=post,
            accounts=(wordpress_account, facebook_account),
        )
    )

    assert len(results) == 2

    wordpress_result, facebook_result = results

    assert wordpress_result.account is wordpress_account
    assert wordpress_result.succeeded is False
    assert isinstance(wordpress_result.error, RuntimeError)
    assert str(wordpress_result.error) == (
        "Unable to create WordPress publisher"
    )

    assert facebook_result.account is facebook_account
    assert facebook_result.succeeded is True
    assert facebook_result.error is None

    assert len(facebook_publisher.published_posts) == 1
    assert facebook_publisher.published_posts[0].source is post


def test_wordpress_tag_resolution_failure_preserves_other_publications() -> None:
    from unittest.mock import Mock

    from socialflow.modules.accounts.models.wordpress_connection_config import (
        WordPressConnectionConfig,
    )
    from socialflow.modules.posts.models.tag import Tag
    from socialflow.modules.wordpress.adapters.wordpress_publisher import (
        WordPressPublisher,
    )

    wordpress_account = Account(
        name="Tagged WordPress",
        destination=PublishingDestination.WORDPRESS,
        wordpress_config=WordPressConnectionConfig(
            site_url="https://example.com",
            username="admin",
        ),
    )

    facebook_account = Account(
        name="Working Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    credential_store = Mock()
    credential_store.get.return_value = "secret"

    post_client = Mock()
    tag_client = Mock()
    tag_client.list_tags.return_value = ()

    facebook_publisher = RecordingPublisher()

    router = PublisherRouter(
        publishers={
            PublishingDestination.FACEBOOK: facebook_publisher,
        },
        account_factories={
            PublishingDestination.WORDPRESS: (
                lambda account: WordPressPublisher(
                    account=account,
                    credential_store=credential_store,
                    post_client=post_client,
                    tag_client=tag_client,
                )
            ),
        },
    )

    repository = InMemoryPublicationRepository()
    progress = []

    service = PublishPost(
        publisher_router=router,
        publication_id_generator=create_publication_id_generator(),
        publication_repository=repository,
        clock=FixedClock(datetime(2026, 10, 16, 12, 0)),
    )

    post = Post(
        text="Publishing with selected tags",
        language=Language.ENGLISH,
        tags=(Tag("MissingTag"),),
        title="WordPress Test Title",
    )

    results = service.execute(
        PublishRequest(
            post=post,
            accounts=(wordpress_account, facebook_account),
        ),
        on_progress=progress.append,
    )

    assert len(results) == 2

    wordpress_result, facebook_result = results

    assert wordpress_result.account is wordpress_account
    assert not wordpress_result.succeeded
    assert isinstance(wordpress_result.error, ValueError)
    assert str(wordpress_result.error) == (
        "WordPress tag not found: MissingTag"
    )

    assert facebook_result.account is facebook_account
    assert facebook_result.succeeded
    assert facebook_result.error is None

    post_client.create_post.assert_not_called()

    assert repository.recent_for_account(wordpress_account) == ()
    assert len(repository.recent_for_account(facebook_account)) == 1

    assert len(facebook_publisher.published_posts) == 1
    assert facebook_publisher.published_posts[0].source is post

    assert progress == list(results)
