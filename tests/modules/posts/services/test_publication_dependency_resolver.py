
import pytest

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.services import (
    publication_dependency_resolver as resolver_module,
)


def make_account(
    destination: PublishingDestination,
    name: str,
) -> Account:
    return Account(
        name=name,
        destination=destination,
    )


def test_resolver_selects_single_facebook_account() -> None:
    facebook = make_account(
        PublishingDestination.FACEBOOK,
        "Facebook Page",
    )
    instagram = make_account(
        PublishingDestination.INSTAGRAM,
        "Instagram Account",
    )

    resolver = resolver_module.PublicationDependencyResolver()

    assert resolver.resolve_facebook_account(
        accounts=(facebook, instagram),
    ) is facebook


def test_resolver_selects_facebook_regardless_of_account_order() -> None:
    facebook = make_account(
        PublishingDestination.FACEBOOK,
        "Facebook Page",
    )
    instagram = make_account(
        PublishingDestination.INSTAGRAM,
        "Instagram Account",
    )

    resolver = resolver_module.PublicationDependencyResolver()

    assert resolver.resolve_facebook_account(
        accounts=(instagram, facebook),
    ) is facebook


def test_resolver_ignores_unrelated_wordpress_accounts() -> None:
    facebook = make_account(
        PublishingDestination.FACEBOOK,
        "Facebook Page",
    )
    instagram = make_account(
        PublishingDestination.INSTAGRAM,
        "Instagram Account",
    )
    wordpress = make_account(
        PublishingDestination.WORDPRESS,
        "WordPress Website",
    )

    resolver = resolver_module.PublicationDependencyResolver()

    assert resolver.resolve_facebook_account(
        accounts=(wordpress, instagram, facebook),
    ) is facebook


@pytest.mark.parametrize("include_wordpress", [False, True])
def test_resolver_rejects_missing_facebook_account(
    include_wordpress: bool,
) -> None:
    instagram = make_account(
        PublishingDestination.INSTAGRAM,
        "Instagram Account",
    )
    wordpress = make_account(
        PublishingDestination.WORDPRESS,
        "WordPress Website",
    )

    accounts = (
        (instagram, wordpress)
        if include_wordpress
        else (instagram,)
    )

    resolver = resolver_module.PublicationDependencyResolver()

    with pytest.raises(
        ValueError,
        match="Facebook account is required",
    ):
        resolver.resolve_facebook_account(
            accounts=accounts,
        )


def test_resolver_rejects_multiple_facebook_accounts() -> None:
    first_facebook = make_account(
        PublishingDestination.FACEBOOK,
        "First Facebook Page",
    )
    second_facebook = make_account(
        PublishingDestination.FACEBOOK,
        "Second Facebook Page",
    )
    instagram = make_account(
        PublishingDestination.INSTAGRAM,
        "Instagram Account",
    )

    resolver = resolver_module.PublicationDependencyResolver()

    with pytest.raises(
        ValueError,
        match="Multiple Facebook accounts",
    ):
        resolver.resolve_facebook_account(
            accounts=(
                first_facebook,
                instagram,
                second_facebook,
            ),
        )


def test_resolver_rejects_empty_account_selection() -> None:
    resolver = resolver_module.PublicationDependencyResolver()

    with pytest.raises(
        ValueError,
        match="Facebook account is required",
    ):
        resolver.resolve_facebook_account(
            accounts=(),
        )
