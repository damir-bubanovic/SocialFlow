"""PublishPost basic tests."""

import pytest
from socialflow.modules.posts.services.errors import (
    EmptyPostError,
)
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.services.publisher_router import PublisherRouter
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.models.publish_request import PublishRequest

from tests.modules.posts.services.publish_post_helpers import (
    FailingPublisher,
    RecordingPublisher,
    create_publication_id_generator,
)


def test_publish_post_publishes_to_requested_accounts() -> None:
    facebook_publisher = RecordingPublisher()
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

    service.execute(request)

    assert len(facebook_publisher.published_posts) == 1
    assert facebook_publisher.published_posts[0].source is post
    assert facebook_publisher.published_posts[0].images == ()

    assert len(wordpress_publisher.published_posts) == 1
    assert wordpress_publisher.published_posts[0].source is post
    assert wordpress_publisher.published_posts[0].images == ()


def test_publish_post_rejects_empty_post() -> None:
    publisher = RecordingPublisher()
    router = PublisherRouter(
        {
            PublishingDestination.FACEBOOK: publisher,
        }
    )

    service = PublishPost(
        publisher_router=router,
        publication_id_generator=create_publication_id_generator(),
    )

    post = Post(
        text="   ",
        language=Language.CROATIAN,
    )
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    request = PublishRequest(
        post=post,
        accounts=(account,),
    )

    with pytest.raises(
        EmptyPostError,
        match="Cannot publish a post without content.",
    ):
        service.execute(request)

    assert publisher.published_posts == []


def test_publish_post_preserves_mixed_language_text_for_all_destinations() -> None:
    destinations = (
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
        PublishingDestination.WORDPRESS,
    )

    publishers = {
        destination: RecordingPublisher()
        for destination in destinations
    }

    service = PublishPost(
        publisher_router=PublisherRouter(publishers),
        publication_id_generator=create_publication_id_generator(),
    )

    mixed_text = (
        "Today we are publishing important news.\n"
        "\n"
        "Danas objavljujemo važnu vijest za naše čitatelje.\n"
        "\n"
        "Thank you for your support."
    )

    post = Post(
        text=mixed_text,
        language=Language.ENGLISH,
    )

    accounts = tuple(
        Account(
            name=f"Test {destination.display_name}",
            destination=destination,
        )
        for destination in destinations
    )

    results = service.execute(
        PublishRequest(
            post=post,
            accounts=accounts,
        )
    )

    assert len(results) == 3
    assert all(result.succeeded for result in results)

    for destination in destinations:
        published_posts = publishers[destination].published_posts

        assert len(published_posts) == 1

        published_post = published_posts[0].source

        assert published_post.text == mixed_text
        assert published_post.language is Language.ENGLISH
        assert published_post is post

    assert post.text == mixed_text


def test_publish_post_preserves_mixed_text_with_croatian_language() -> None:
    publisher = RecordingPublisher()

    service = PublishPost(
        publisher_router=PublisherRouter({
            PublishingDestination.WORDPRESS: publisher,
        }),
        publication_id_generator=create_publication_id_generator(),
    )

    mixed_text = (
        "Today we are publishing important news.\n"
        "\n"
        "Danas objavljujemo važnu vijest za naše čitatelje."
    )

    post = Post(
        text=mixed_text,
        language=Language.CROATIAN,
    )

    account = Account(
        name="Test WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    results = service.execute(
        PublishRequest(
            post=post,
            accounts=(account,),
        )
    )

    assert len(results) == 1
    assert results[0].succeeded

    assert len(publisher.published_posts) == 1

    published_post = publisher.published_posts[0].source

    assert published_post.text == mixed_text
    assert published_post.language is Language.CROATIAN
    assert published_post is post


def test_publish_post_reports_progress_for_each_account() -> None:
    """Report each completed account while preserving final results."""
    facebook_publisher = RecordingPublisher()
    wordpress_publisher = FailingPublisher()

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

    accounts = (
        Account(
            name="Main Facebook",
            destination=PublishingDestination.FACEBOOK,
        ),
        Account(
            name="Main Website",
            destination=PublishingDestination.WORDPRESS,
        ),
    )

    request = PublishRequest(
        post=Post(
            text="Publishing progress test",
            language=Language.ENGLISH,
        ),
        accounts=accounts,
    )

    progress = []

    results = service.execute(
        request,
        on_progress=progress.append,
    )

    assert len(progress) == 2
    assert progress == list(results)

    assert progress[0].account == accounts[0]
    assert progress[0].succeeded

    assert progress[1].account == accounts[1]
    assert not progress[1].succeeded
    assert isinstance(progress[1].error, RuntimeError)


@pytest.mark.parametrize(
    "assisted_mode",
    [False, True],
)
@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.FACEBOOK,
        PublishingDestination.WORDPRESS,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_publish_post_rejects_duplicate_accounts_in_all_modes(
    assisted_mode: bool,
    destination: PublishingDestination,
) -> None:
    """Reject duplicate account IDs before publishing."""
    publisher = RecordingPublisher()

    service = PublishPost(
        publisher_router=PublisherRouter(
            {destination: publisher},
        ),
        publication_id_generator=create_publication_id_generator(),
        facebook_assisted_instagram=assisted_mode,
    )

    account = Account(
        name="Publishing account",
        destination=destination,
    )

    request = PublishRequest(
        post=Post(
            text="Duplicate account protection",
            language=Language.ENGLISH,
        ),
        accounts=(account, account),
    )

    progress = []

    with pytest.raises(
        ValueError,
        match="Duplicate publishing accounts",
    ):
        service.execute(
            request,
            on_progress=progress.append,
        )

    assert publisher.published_posts == []
    assert progress == []


@pytest.mark.parametrize(
    "first_publication_fails",
    [False, True],
)
def test_progress_callback_failure_does_not_interrupt_publishing(
    caplog,
    first_publication_fails: bool,
) -> None:
    """Preserve publication results when progress reporting fails."""
    facebook_publisher = (
        FailingPublisher()
        if first_publication_fails
        else RecordingPublisher()
    )
    wordpress_publisher = RecordingPublisher()

    service = PublishPost(
        publisher_router=PublisherRouter(
            {
                PublishingDestination.FACEBOOK: facebook_publisher,
                PublishingDestination.WORDPRESS: wordpress_publisher,
            },
        ),
        publication_id_generator=create_publication_id_generator(),
    )

    accounts = (
        Account(
            name="Facebook Page",
            destination=PublishingDestination.FACEBOOK,
        ),
        Account(
            name="WordPress Website",
            destination=PublishingDestination.WORDPRESS,
        ),
    )

    request = PublishRequest(
        post=Post(
            text="Progress callback isolation",
            language=Language.ENGLISH,
        ),
        accounts=accounts,
    )

    progress = []

    def report_progress(result) -> None:
        progress.append(result)

        if len(progress) == 1:
            raise RuntimeError("sensitive-callback-details")

    results = service.execute(
        request,
        on_progress=report_progress,
    )

    assert len(results) == 2
    assert tuple(result.account for result in results) == accounts

    assert results[0].succeeded is not first_publication_fails
    assert results[1].succeeded

    if first_publication_fails:
        assert isinstance(results[0].error, RuntimeError)
    else:
        assert results[0].error is None

    assert results[1].error is None
    assert len(wordpress_publisher.published_posts) == 1
    assert progress == list(results)

    assert "Progress callback failed" in caplog.text
    assert "sensitive-callback-details" not in caplog.text
    assert "RuntimeError" in caplog.text

    assert all(
        account.name not in caplog.text
        for account in request.accounts
    )

    assert all(
        record.exc_info is None
        for record in caplog.records
    )
