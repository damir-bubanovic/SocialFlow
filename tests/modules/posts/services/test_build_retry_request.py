from pathlib import Path

import pytest

from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.modules.posts.services.build_retry_request import (
    BuildRetryRequest,
)
from socialflow.modules.posts.services.errors import (
    PublicationOutcomeUnknownError,
)
from socialflow.modules.posts.services.publish_result import PublishResult
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.models.publish_request import PublishRequest


def create_request() -> PublishRequest:
    """Create a request targeting Facebook and WordPress."""
    post = Post(
        text="Hello from SocialFlow",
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

    return PublishRequest(
        post=post,
        accounts=(facebook, wordpress),
    )


def test_retry_request_contains_only_failed_accounts() -> None:
    request = create_request()
    facebook, wordpress = request.accounts

    results = (
        PublishResult(account=facebook, succeeded=True),
        PublishResult(
            account=wordpress,
            succeeded=False,
            error=RuntimeError("WordPress publishing failed."),
        ),
    )

    retry_request = BuildRetryRequest().execute(request, results)

    assert retry_request is not None
    assert retry_request.post is request.post
    assert retry_request.accounts == (wordpress,)


def test_retry_request_is_none_when_all_accounts_succeed() -> None:
    request = create_request()

    results = tuple(
        PublishResult(account=account, succeeded=True)
        for account in request.accounts
    )

    retry_request = BuildRetryRequest().execute(request, results)

    assert retry_request is None

def test_retry_request_ignores_successful_publish_with_persistence_error() -> None:
    """A local history failure must not trigger duplicate remote publishing."""
    request = create_request()
    facebook, wordpress = request.accounts

    results = (
        PublishResult(
            account=facebook,
            succeeded=True,
            persistence_error=OSError("History storage failed."),
        ),
        PublishResult(
            account=wordpress,
            succeeded=True,
        ),
    )

    retry_request = BuildRetryRequest().execute(request, results)

    assert retry_request is None


def test_retry_request_excludes_persistence_warning_from_mixed_results() -> None:
    """Only genuine remote publishing failures are eligible for retry."""
    request = create_request()
    facebook, wordpress = request.accounts

    results = (
        PublishResult(
            account=facebook,
            succeeded=True,
            persistence_error=OSError("History storage failed."),
        ),
        PublishResult(
            account=wordpress,
            succeeded=False,
            error=RuntimeError("WordPress publishing failed."),
        ),
    )

    retry_request = BuildRetryRequest().execute(request, results)

    assert retry_request is not None
    assert retry_request.post is request.post
    assert retry_request.accounts == (wordpress,)

def test_retry_request_contains_all_failed_accounts() -> None:
    request = create_request()

    results = tuple(
        PublishResult(
            account=account,
            succeeded=False,
            error=RuntimeError("Publishing failed."),
        )
        for account in request.accounts
    )

    retry_request = BuildRetryRequest().execute(request, results)

    assert retry_request is not None
    assert retry_request.accounts == request.accounts


def test_retry_request_preserves_original_account_order() -> None:
    request = create_request()
    facebook, wordpress = request.accounts

    results = (
        PublishResult(
            account=wordpress,
            succeeded=False,
            error=RuntimeError("WordPress failed."),
        ),
        PublishResult(
            account=facebook,
            succeeded=False,
            error=RuntimeError("Facebook failed."),
        ),
    )

    retry_request = BuildRetryRequest().execute(request, results)

    assert retry_request is not None
    assert retry_request.accounts == (facebook, wordpress)

@pytest.mark.parametrize(
    (
        "facebook_succeeded",
        "instagram_succeeded",
        "wordpress_succeeded",
        "assisted",
        "expected_destinations",
    ),
    [
        (False, False, True, True, ("instagram", "facebook")),
        (True, False, True, True, ()),
        (False, True, True, True, ("facebook",)),
        (True, True, True, True, ()),
        (True, False, False, True, ("wordpress",)),
        (False, False, False, True, ("instagram", "facebook", "wordpress")),
        (True, False, True, False, ("instagram",)),
        (True, False, False, False, ("instagram", "wordpress")),
    ],
)

def test_retry_request_respects_facebook_assisted_instagram_dependency(
    tmp_path: Path,
    facebook_succeeded: bool,
    instagram_succeeded: bool,
    wordpress_succeeded: bool,
    assisted: bool,
    expected_destinations: tuple[str, ...],
) -> None:
    image_path = tmp_path / "photo.jpg"
    image_path.touch()

    facebook = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    instagram = Account(
        name="Main Instagram",
        destination=PublishingDestination.INSTAGRAM,
    )

    wordpress = Account(
        name="Main Website",
        destination=PublishingDestination.WORDPRESS,
    )

    request = PublishRequest(
        post=Post(
            text="Facebook-assisted Instagram retry test",
            language=Language.ENGLISH,
            images=(
                ImageAttachment(path=image_path),
            ),
        ),
        accounts=(instagram, facebook, wordpress),
    )

    results = tuple(
        PublishResult(
            account=account,
            succeeded=succeeded,
            error=(
                None
                if succeeded
                else RuntimeError("Publishing failed.")
            ),
        )
        for account, succeeded in (
            (facebook, facebook_succeeded),
            (wordpress, wordpress_succeeded),
            (instagram, instagram_succeeded),
        )
    )

    retry_request = BuildRetryRequest.execute(
        request,
        results,
        facebook_assisted_instagram=assisted,
    )

    if not expected_destinations:
        assert retry_request is None
        return

    assert retry_request is not None
    assert retry_request.post is request.post

    assert tuple(
        account.destination.value
        for account in retry_request.accounts
    ) == expected_destinations

@pytest.mark.parametrize(
    ("facebook_count", "image_count", "instagram_retryable"),
    [
        (0, 1, False),
        (1, 0, False),
        (1, 1, True),
        (1, 2, False),
        (2, 1, False),
        (3, 1, False),
    ],
)
def test_retry_request_validates_facebook_assisted_dependency_boundaries(
    tmp_path: Path,
    facebook_count: int,
    image_count: int,
    instagram_retryable: bool,
) -> None:
    facebook_accounts = tuple(
        Account(
            name=f"Facebook Page {index + 1}",
            destination=PublishingDestination.FACEBOOK,
        )
        for index in range(facebook_count)
    )

    instagram = Account(
        name="Main Instagram",
        destination=PublishingDestination.INSTAGRAM,
    )

    wordpress = Account(
        name="Main Website",
        destination=PublishingDestination.WORDPRESS,
    )

    images = []

    for index in range(image_count):
        image_path = tmp_path / f"photo-{index + 1}.jpg"
        image_path.touch()

        images.append(
            ImageAttachment(path=image_path)
        )

    request = PublishRequest(
        post=Post(
            text="Retry dependency boundary test",
            language=Language.ENGLISH,
            images=tuple(images),
        ),
        accounts=(instagram, *facebook_accounts, wordpress),
    )

    results = tuple(
        PublishResult(
            account=account,
            succeeded=False,
            error=RuntimeError("Publishing failed."),
        )
        for account in request.accounts
    )

    retry_request = BuildRetryRequest.execute(
        request,
        results,
        facebook_assisted_instagram=True,
    )

    expected_accounts = (
        request.accounts
        if instagram_retryable
        else (*facebook_accounts, wordpress)
    )

    assert retry_request is not None
    assert retry_request.post is request.post
    assert retry_request.accounts == expected_accounts

@pytest.mark.parametrize("uncertain_index", [0, 1])
def test_retry_excludes_uncertain_publication(
    uncertain_index: int,
) -> None:
    request = create_request()

    results = tuple(
        PublishResult(
            account=account,
            succeeded=False,
            error=(
                PublicationOutcomeUnknownError(
                    "Remote publication could not be confirmed."
                )
                if index == uncertain_index
                else RuntimeError("Publishing failed.")
            ),
        )
        for index, account in enumerate(request.accounts)
    )

    retry_request = BuildRetryRequest.execute(request, results)

    assert retry_request is not None
    assert retry_request.post is request.post
    assert retry_request.accounts == (
        request.accounts[1 - uncertain_index],
    )


def test_retry_is_none_when_all_outcomes_are_uncertain() -> None:
    request = create_request()

    results = tuple(
        PublishResult(
            account=account,
            succeeded=False,
            error=PublicationOutcomeUnknownError(
                "Remote publication could not be confirmed."
            ),
        )
        for account in request.accounts
    )

    assert BuildRetryRequest.execute(request, results) is None


def test_uncertain_facebook_blocks_assisted_instagram_retry(
    tmp_path: Path,
) -> None:
    image_path = tmp_path / "photo.jpg"
    image_path.touch()

    facebook = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    instagram = Account(
        name="Main Instagram",
        destination=PublishingDestination.INSTAGRAM,
    )

    wordpress = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    request = PublishRequest(
        post=Post(
            text="Retry safety test",
            language=Language.ENGLISH,
            images=(ImageAttachment(path=image_path),),
        ),
        accounts=(instagram, facebook, wordpress),
    )

    results = (
        PublishResult(
            account=facebook,
            succeeded=False,
            error=PublicationOutcomeUnknownError(
                "Facebook publication could not be confirmed."
            ),
        ),
        PublishResult(
            account=instagram,
            succeeded=False,
            error=RuntimeError("Facebook dependency unavailable."),
        ),
        PublishResult(
            account=wordpress,
            succeeded=False,
            error=RuntimeError("WordPress publishing failed."),
        ),
    )

    retry_request = BuildRetryRequest.execute(
        request,
        results,
        facebook_assisted_instagram=True,
    )

    assert retry_request is not None
    assert retry_request.post is request.post
    assert retry_request.accounts == (wordpress,)
