
from collections.abc import Callable

from socialflow.modules.posts.services.publisher import Publisher
from socialflow.modules.posts.services.errors import PublisherNotConfiguredError
from socialflow.modules.accounts.models.account import Account
from socialflow.core.destination import PublishingDestination


PublisherFactory = Callable[[Account], Publisher]

ContextPublisherFactory = Callable[
    [Account, object],
    Publisher,
]


class PublisherRouter:
    """Resolve publishers for publishing destinations and accounts."""

    def __init__(
        self,
        publishers: dict[PublishingDestination, Publisher],
        account_factories: (
            dict[PublishingDestination, PublisherFactory] | None
        ) = None,
        context_factories: (
            dict[PublishingDestination, ContextPublisherFactory] | None
        ) = None,
    ) -> None:
        self._publishers = dict(publishers)
        self._account_factories = dict(account_factories or {})
        self._context_factories = dict(context_factories or {})


    def snapshot(
        self,
        *,
        account_factories: (
            dict[PublishingDestination, PublisherFactory] | None
        ) = None,
        context_factories: (
            dict[PublishingDestination, ContextPublisherFactory] | None
        ) = None,
    ) -> "PublisherRouter":
        """Create an isolated router with operation-specific factory overrides."""

        return PublisherRouter(
            publishers=self._publishers,
            account_factories={
                **self._account_factories,
                **(account_factories or {}),
            },
            context_factories={
                **self._context_factories,
                **(context_factories or {}),
            },
        )


    def publisher_for(
        self,
        destination: PublishingDestination,
    ) -> Publisher:
        try:
            return self._publishers[destination]
        except KeyError as error:
            raise PublisherNotConfiguredError(
                f"No publisher configured for {destination}."
            ) from error

    def publisher_for_account(
        self,
        account: Account,
    ) -> Publisher:
        factory = self._account_factories.get(
            account.destination
        )

        if factory is not None:
            return factory(account)

        return self.publisher_for(account.destination)

    def publisher_for_account_with_context(
        self,
        *,
        account: Account,
        context: object,
    ) -> Publisher:
        """Resolve an operation-specific publisher for an account."""

        factory = self._context_factories.get(
            account.destination
        )

        if factory is None:
            raise PublisherNotConfiguredError(
                "No context-aware publisher configured "
                f"for {account.destination}."
            )

        return factory(account, context)
