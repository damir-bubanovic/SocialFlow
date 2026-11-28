
from unittest.mock import Mock

import pytest

from socialflow.modules.posts.services.errors import (
    PublisherNotConfiguredError,
)
from socialflow.modules.posts.services.publisher import Publisher
from socialflow.modules.posts.services.publisher_router import PublisherRouter
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.post import Post
from socialflow.core.destination import PublishingDestination


class RecordingPublisher(Publisher):
    """Test publisher used for routing assertions."""

    def publish(self, post: Post) -> None:
        pass


def test_publisher_router_returns_publisher_for_destination() -> None:
    facebook_publisher = RecordingPublisher()

    router = PublisherRouter(
        {
            PublishingDestination.FACEBOOK: facebook_publisher,
        }
    )

    publisher = router.publisher_for(
        PublishingDestination.FACEBOOK
    )

    assert publisher is facebook_publisher


def test_publisher_router_rejects_unconfigured_destination() -> None:
    router = PublisherRouter({})

    with pytest.raises(
        PublisherNotConfiguredError,
        match="No publisher configured for instagram.",
    ):
        router.publisher_for(PublishingDestination.INSTAGRAM)


def test_publisher_for_account_uses_account_factory() -> None:
    wordpress_publisher = Mock()
    wordpress_factory = Mock(return_value=wordpress_publisher)

    router = PublisherRouter(
        publishers={},
        account_factories={
            PublishingDestination.WORDPRESS: wordpress_factory,
        },
    )

    account = Account(
        name="Test WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    result = router.publisher_for_account(account)

    assert result is wordpress_publisher
    wordpress_factory.assert_called_once_with(account)


def test_publisher_for_account_falls_back_to_destination() -> None:
    facebook_publisher = Mock()

    router = PublisherRouter(
        publishers={
            PublishingDestination.FACEBOOK: facebook_publisher,
        },
    )

    account = Account(
        name="Test Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    result = router.publisher_for_account(account)

    assert result is facebook_publisher


def test_publisher_for_account_rejects_unconfigured_destination() -> None:
    router = PublisherRouter(publishers={})

    account = Account(
        name="Unconfigured WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    with pytest.raises(PublisherNotConfiguredError):
        router.publisher_for_account(account)


def test_different_wordpress_accounts_get_separate_publishers() -> None:
    first_account = Account(
        name="WordPress Site One",
        destination=PublishingDestination.WORDPRESS,
    )

    second_account = Account(
        name="WordPress Site Two",
        destination=PublishingDestination.WORDPRESS,
    )

    first_publisher = Mock(spec=Publisher)
    second_publisher = Mock(spec=Publisher)

    wordpress_factory = Mock(
        side_effect=[first_publisher, second_publisher]
    )

    router = PublisherRouter(
        publishers={},
        account_factories={
            PublishingDestination.WORDPRESS: wordpress_factory,
        },
    )

    result_one = router.publisher_for_account(first_account)
    result_two = router.publisher_for_account(second_account)

    assert result_one is first_publisher
    assert result_two is second_publisher
    assert result_one is not result_two

    assert wordpress_factory.call_count == 2
    assert wordpress_factory.call_args_list == [
        ((first_account,), {}),
        ((second_account,), {}),
    ]

def test_different_facebook_accounts_get_separate_publishers() -> None:
    first_account = Account(
        name="Facebook Page One",
        destination=PublishingDestination.FACEBOOK,
    )

    second_account = Account(
        name="Facebook Page Two",
        destination=PublishingDestination.FACEBOOK,
    )

    first_publisher = Mock(spec=Publisher)
    second_publisher = Mock(spec=Publisher)

    facebook_factory = Mock(
        side_effect=[first_publisher, second_publisher]
    )

    router = PublisherRouter(
        publishers={},
        account_factories={
            PublishingDestination.FACEBOOK: facebook_factory,
        },
    )

    result_one = router.publisher_for_account(first_account)
    result_two = router.publisher_for_account(second_account)

    assert result_one is first_publisher
    assert result_two is second_publisher
    assert result_one is not result_two

    assert facebook_factory.call_count == 2
    assert facebook_factory.call_args_list == [
        ((first_account,), {}),
        ((second_account,), {}),
    ]


def test_context_aware_router_uses_context_factory() -> None:
    account = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    context = object()
    publisher = Mock(spec=Publisher)
    context_factory = Mock(return_value=publisher)

    router = PublisherRouter(
        publishers={},
        context_factories={
            PublishingDestination.INSTAGRAM: context_factory,
        },
    )

    result = router.publisher_for_account_with_context(
        account=account,
        context=context,
    )

    assert result is publisher

    context_factory.assert_called_once_with(
        account,
        context,
    )


def test_context_aware_router_does_not_use_regular_factory() -> None:
    account = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    context = object()
    publisher = Mock(spec=Publisher)

    regular_factory = Mock()
    context_factory = Mock(return_value=publisher)

    router = PublisherRouter(
        publishers={},
        account_factories={
            PublishingDestination.INSTAGRAM: regular_factory,
        },
        context_factories={
            PublishingDestination.INSTAGRAM: context_factory,
        },
    )

    result = router.publisher_for_account_with_context(
        account=account,
        context=context,
    )

    assert result is publisher

    regular_factory.assert_not_called()
    context_factory.assert_called_once_with(account, context)


def test_context_aware_router_rejects_missing_context_factory() -> None:
    account = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    regular_factory = Mock()

    router = PublisherRouter(
        publishers={},
        account_factories={
            PublishingDestination.INSTAGRAM: regular_factory,
        },
        context_factories={},
    )

    with pytest.raises(
        PublisherNotConfiguredError,
        match="No context-aware publisher configured",
    ):
        router.publisher_for_account_with_context(
            account=account,
            context=object(),
        )

    regular_factory.assert_not_called()


def test_regular_routing_does_not_use_context_factory() -> None:
    account = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    publisher = Mock(spec=Publisher)
    regular_factory = Mock(return_value=publisher)
    context_factory = Mock()

    router = PublisherRouter(
        publishers={},
        account_factories={
            PublishingDestination.INSTAGRAM: regular_factory,
        },
        context_factories={
            PublishingDestination.INSTAGRAM: context_factory,
        },
    )

    assert router.publisher_for_account(account) is publisher

    regular_factory.assert_called_once_with(account)
    context_factory.assert_not_called()


def test_context_aware_router_preserves_operation_isolation() -> None:
    account = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    first_context = object()
    second_context = object()

    first_publisher = Mock(spec=Publisher)
    second_publisher = Mock(spec=Publisher)

    context_factory = Mock(
        side_effect=[
            first_publisher,
            second_publisher,
        ],
    )

    router = PublisherRouter(
        publishers={},
        context_factories={
            PublishingDestination.INSTAGRAM: context_factory,
        },
    )

    first_result = router.publisher_for_account_with_context(
        account=account,
        context=first_context,
    )

    second_result = router.publisher_for_account_with_context(
        account=account,
        context=second_context,
    )

    assert first_result is first_publisher
    assert second_result is second_publisher
    assert first_result is not second_result

    assert context_factory.call_args_list == [
        ((account, first_context), {}),
        ((account, second_context), {}),
    ]


def test_router_snapshot_preserves_original_account_factory() -> None:
    account = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    original_publisher = Mock(spec=Publisher)
    snapshot_publisher = Mock(spec=Publisher)

    original_factory = Mock(
        return_value=original_publisher,
    )

    snapshot_factory = Mock(
        return_value=snapshot_publisher,
    )

    router = PublisherRouter(
        publishers={},
        account_factories={
            PublishingDestination.INSTAGRAM: original_factory,
        },
    )

    snapshot = router.snapshot(
        account_factories={
            PublishingDestination.INSTAGRAM: snapshot_factory,
        },
    )

    assert snapshot is not router

    assert router.publisher_for_account(account) is original_publisher
    assert snapshot.publisher_for_account(account) is snapshot_publisher

    original_factory.assert_called_once_with(account)
    snapshot_factory.assert_called_once_with(account)


def test_router_snapshot_preserves_original_context_factory() -> None:
    account = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    context = object()

    original_publisher = Mock(spec=Publisher)
    snapshot_publisher = Mock(spec=Publisher)

    original_factory = Mock(
        return_value=original_publisher,
    )

    snapshot_factory = Mock(
        return_value=snapshot_publisher,
    )

    router = PublisherRouter(
        publishers={},
        context_factories={
            PublishingDestination.INSTAGRAM: original_factory,
        },
    )

    snapshot = router.snapshot(
        context_factories={
            PublishingDestination.INSTAGRAM: snapshot_factory,
        },
    )

    assert router.publisher_for_account_with_context(
        account=account,
        context=context,
    ) is original_publisher

    assert snapshot.publisher_for_account_with_context(
        account=account,
        context=context,
    ) is snapshot_publisher

    original_factory.assert_called_once_with(account, context)
    snapshot_factory.assert_called_once_with(account, context)


def test_router_snapshot_preserves_unmodified_destinations() -> None:
    facebook = Account(
        name="Facebook Page",
        destination=PublishingDestination.FACEBOOK,
    )

    wordpress = Account(
        name="WordPress Account",
        destination=PublishingDestination.WORDPRESS,
    )

    facebook_publisher = Mock(spec=Publisher)
    wordpress_publisher = Mock(spec=Publisher)

    wordpress_factory = Mock(
        return_value=wordpress_publisher,
    )

    router = PublisherRouter(
        publishers={
            PublishingDestination.FACEBOOK: facebook_publisher,
        },
        account_factories={
            PublishingDestination.WORDPRESS: wordpress_factory,
        },
    )

    snapshot = router.snapshot(
        account_factories={
            PublishingDestination.INSTAGRAM: Mock(
                return_value=Mock(spec=Publisher),
            ),
        },
    )

    assert snapshot.publisher_for_account(
        facebook,
    ) is facebook_publisher

    assert snapshot.publisher_for_account(
        wordpress,
    ) is wordpress_publisher

    wordpress_factory.assert_called_once_with(wordpress)


def test_router_snapshots_are_isolated() -> None:
    account = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    original_publisher = Mock(spec=Publisher)
    first_publisher = Mock(spec=Publisher)
    second_publisher = Mock(spec=Publisher)

    router = PublisherRouter(
        publishers={
            PublishingDestination.INSTAGRAM: original_publisher,
        },
    )

    first_snapshot = router.snapshot(
        account_factories={
            PublishingDestination.INSTAGRAM: Mock(
                return_value=first_publisher,
            ),
        },
    )

    second_snapshot = router.snapshot(
        account_factories={
            PublishingDestination.INSTAGRAM: Mock(
                return_value=second_publisher,
            ),
        },
    )

    assert first_snapshot is not second_snapshot

    assert router.publisher_for_account(account) is original_publisher

    assert first_snapshot.publisher_for_account(
        account,
    ) is first_publisher

    assert second_snapshot.publisher_for_account(
        account,
    ) is second_publisher
