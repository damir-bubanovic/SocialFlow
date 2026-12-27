"""Integration tests for Facebook-assisted Instagram publishing."""

import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs
from unittest.mock import Mock, call

import pytest
from PIL import Image

from socialflow.application.time.clock import Clock
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.models.facebook_page_config import (
    FacebookPageConfig,
)
from socialflow.modules.accounts.models.instagram_account_config import (
    InstagramAccountConfig,
)
from socialflow.modules.accounts.services.facebook_credential_keys import (
    FacebookCredentialKeys,
)
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)
from socialflow.modules.facebook.adapters.facebook_publisher import (
    FacebookPublisher,
)
from socialflow.modules.facebook.api.facebook_api_error import (
    FacebookApiError,
)
from socialflow.modules.facebook.api.facebook_graph_client import (
    FacebookGraphClient,
)
from socialflow.modules.facebook.api.facebook_http_transport import (
    FacebookHttpResponse,
    FacebookHttpTransport,
)
from socialflow.modules.facebook.services.facebook_publishing_service import (
    FacebookPublishingService,
)
from socialflow.modules.instagram.adapters.instagram_publisher import (
    InstagramPublisher,
)
from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)
from socialflow.modules.instagram.api.instagram_graph_client import (
    InstagramGraphClient,
)
from socialflow.modules.instagram.api.instagram_http_transport import (
    InstagramHttpResponse,
    InstagramHttpTransport,
)
from socialflow.modules.instagram.auth.instagram_account_access import (
    InstagramAccountAccessError,
)
from socialflow.modules.instagram.services.instagram_image_provider_config import (
    InstagramImageProviderConfig,
    InstagramImageProviderType,
)
from socialflow.modules.instagram.services.instagram_image_provider_factory import (
    InstagramImageProviderFactory,
)
from socialflow.modules.instagram.services.instagram_publishing_service import (
    InstagramPublishingService,
)
from socialflow.modules.posts.models.image_attachment import (
    ImageAttachment,
)
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.models.rich_text_document import (
    RichTextDocument,
)
from socialflow.modules.posts.models.publish_request import PublishRequest
from socialflow.modules.posts.repositories.json_publication_repository import (
    JsonPublicationRepository,
)
from socialflow.modules.posts.services.default_image_profiles import (
    DEFAULT_IMAGE_PROFILES,
)
from socialflow.modules.posts.services.facebook_assisted_publication_context import (
    FacebookAssistedPublicationContext,
)
from socialflow.modules.posts.services.image_preparation_service import (
    ImagePreparationService,
)
from socialflow.modules.posts.services.image_profile_provider import (
    ImageProfileProvider,
)
from socialflow.modules.posts.services.publication_operation_snapshot import (
    PublicationOperationSnapshot,
)
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.services.publisher_router import (
    PublisherRouter,
)
from socialflow.modules.posts.services.uuid_publication_id_generator import (
    UuidPublicationIdGenerator,
)


@pytest.mark.parametrize(
    ("failure_stage", "use_rich_text"),
    [
        (None, False),
        (None, True),
        ("facebook-upload", False),
        ("instagram-preflight-expired", False),
        ("instagram-preflight-mismatch", False),
        ("facebook-cdn-api", False),
        ("facebook-cdn-untrusted", False),
        ("facebook-cdn-empty", False),
        ("instagram-container-create", False),
        ("instagram-container-error", False),
        ("instagram-container-expired", False),
        ("instagram-media-publish", False),
        ("facebook-persistence", False),
        ("instagram-persistence", False),
        ("facebook-cleanup", False),
        ("instagram-cleanup", False),
        ("instagram-ready-after-one-delay", False),
        ("instagram-ready-after-two-delays", False),
        ("instagram-polling-exhausted", False),
    ],
    ids=[
        "successful-publishing",
        "rich-text-successful-publishing",
        "facebook-upload-failure",
        "instagram-preflight-expired-token",
        "instagram-preflight-identity-mismatch",
        "facebook-cdn-api-failure",
        "facebook-cdn-untrusted-url",
        "facebook-cdn-empty-images",
        "instagram-container-creation-failure",
        "instagram-container-processing-error",
        "instagram-container-expired",
        "instagram-media-publishing-failure",
        "facebook-history-persistence-failure",
        "instagram-history-persistence-failure",
        "facebook-image-cleanup-failure",
        "instagram-image-cleanup-failure",
        "instagram-ready-after-one-delay",
        "instagram-ready-after-two-delays",
        "instagram-polling-exhausted",
    ],
)
def test_facebook_assisted_instagram_publishing_pipeline(
    tmp_path: Path,
    failure_stage: str | None,
    use_rich_text: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_path = tmp_path / "holiday photo.png"

    Image.new(
        "RGB",
        (1600, 1200),
        color=(100, 150, 200),
    ).save(source_path, format="PNG")

    original_bytes = source_path.read_bytes()
    output_directory = tmp_path / "prepared"

    facebook_account = Account(
        name="Test Facebook Page",
        destination=PublishingDestination.FACEBOOK,
        facebook_config=FacebookPageConfig(
            page_id="123456789",
            page_name="Test Facebook Page",
        ),
    )

    instagram_account = Account(
        name="Test Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="987654321",
            username="test_instagram",
        ),
    )

    facebook_token = "test-facebook-token"
    instagram_token = "test-instagram-token"

    facebook_key = FacebookCredentialKeys.page_access_token(
        facebook_account
    )
    instagram_key = InstagramCredentialKeys.identity_bound_access_token(
        instagram_account
    )

    credentials = Mock()
    credentials.get.side_effect = {
        facebook_key: facebook_token,
        instagram_key: instagram_token,
    }.__getitem__

    signed_image_url = (
        "https://scontent.example.fbcdn.net/"
        "photo.jpg?oh=abc%2Bdef&oe=123456&signature=a%2Fb"
    )

    facebook_transport = Mock(spec=FacebookHttpTransport)
    instagram_transport = Mock(spec=InstagramHttpTransport)

    http_requests = Mock()
    http_requests.attach_mock(
        facebook_transport,
        "facebook",
    )
    http_requests.attach_mock(
        instagram_transport,
        "instagram",
    )

    if failure_stage == "facebook-upload":
        facebook_transport.post.return_value = FacebookHttpResponse(
            status_code=400,
            body=(
                b'{"error":{'
                b'"message":"Sensitive Facebook upload error",'
                b'"type":"OAuthException",'
                b'"code":100'
                b'}}'
            ),
        )
    else:
        facebook_transport.post.return_value = FacebookHttpResponse(
            status_code=200,
            body=b'{"id":"1001"}',
        )

    facebook_transport.get.return_value = FacebookHttpResponse(
        status_code=200,
        body=json.dumps(
            {
                "images": [
                    {
                        "source": (
                            "https://scontent.example.fbcdn.net/"
                            "small.jpg"
                        ),
                        "width": 320,
                        "height": 240,
                    },
                    {
                        "source": signed_image_url,
                        "width": 1600,
                        "height": 1200,
                    },
                ]
            }
        ).encode("utf-8"),
    )

    if failure_stage == "facebook-cdn-api":
        facebook_transport.get.return_value = FacebookHttpResponse(
            status_code=400,
            body=(
                b'{"error":{'
                b'"message":"Sensitive Facebook CDN lookup error",'
                b'"type":"OAuthException",'
                b'"code":100'
                b'}}'
            ),
        )

    elif failure_stage == "facebook-cdn-untrusted":
        facebook_transport.get.return_value = FacebookHttpResponse(
            status_code=200,
            body=json.dumps(
                {
                    "images": [
                        {
                            "source": (
                                "https://fbcdn.net.example.com/"
                                "photo.jpg?signature=sensitive-value"
                            ),
                            "width": 1600,
                            "height": 1200,
                        }
                    ]
                }
            ).encode("utf-8"),
        )


    elif failure_stage == "facebook-cdn-empty":
        facebook_transport.get.return_value = FacebookHttpResponse(
            status_code=200,
            body=b'{"images":[]}',
        )

    facebook_transport.get.side_effect = [
        FacebookHttpResponse(
            status_code=200,
            body=b'{"id":"123456789"}',
        ),
        facebook_transport.get.return_value,
    ]

    instagram_transport.post.side_effect = [
        InstagramHttpResponse(
            status_code=200,
            body=b'{"id":"2001"}',
        ),
        InstagramHttpResponse(
            status_code=200,
            body=b'{"id":"3001"}',
        ),
    ]

    instagram_get_responses = [
        InstagramHttpResponse(
            status_code=200,
            body=b'{"status_code":"FINISHED"}',
        ),
        InstagramHttpResponse(
            status_code=200,
            body=b'{"status_code":"FINISHED"}',
        ),
    ]

    expected_polling_delays = {
        "instagram-ready-after-one-delay": 1,
        "instagram-ready-after-two-delays": 2,
        "instagram-polling-exhausted": 2,
    }.get(failure_stage, 0)

    if expected_polling_delays:
        instagram_get_responses = [
            *[
                InstagramHttpResponse(
                    status_code=200,
                    body=b'{"status_code":"IN_PROGRESS"}',
                )
                for _ in range(expected_polling_delays)
            ],
            InstagramHttpResponse(
                status_code=200,
                body=b'{"status_code":"FINISHED"}',
            ),
            InstagramHttpResponse(
                status_code=200,
                body=b'{"status_code":"FINISHED"}',
            ),
        ]

    if failure_stage == "instagram-polling-exhausted":
        instagram_get_responses = [
            InstagramHttpResponse(
                status_code=200,
                body=b'{"status_code":"IN_PROGRESS"}',
            )
            for _ in range(3)
        ]

    instagram_error_response = InstagramHttpResponse(
        status_code=400,
        body=(
            b'{"error":{'
            b'"message":"Sensitive Instagram API error",'
            b'"type":"OAuthException",'
            b'"code":100'
            b'}}'
        ),
    )

    if failure_stage == "instagram-container-create":
        instagram_transport.post.side_effect = [
            instagram_error_response,
        ]

    elif failure_stage == "instagram-container-error":
        instagram_get_responses = [
            InstagramHttpResponse(
                status_code=200,
                body=b'{"status_code":"ERROR"}',
            ),
        ]

    elif failure_stage == "instagram-container-expired":
        instagram_get_responses = [
            InstagramHttpResponse(
                status_code=200,
                body=b'{"status_code":"EXPIRED"}',
            ),
        ]

    elif failure_stage == "instagram-media-publish":
        instagram_transport.post.side_effect = [
            InstagramHttpResponse(
                status_code=200,
                body=b'{"id":"2001"}',
            ),
            instagram_error_response,
        ]

    instagram_preflight_response = InstagramHttpResponse(
        status_code=200,
        body=b'{"id":"987654321","username":"test_instagram"}',
    )

    if failure_stage == "instagram-preflight-expired":
        instagram_preflight_response = InstagramHttpResponse(
            status_code=400,
            body=(
                b'{"error":{'
                b'"message":"Sensitive Instagram token error",'
                b'"type":"OAuthException",'
                b'"code":190'
                b'}}'
            ),
        )

    elif failure_stage == "instagram-preflight-mismatch":
        instagram_preflight_response = InstagramHttpResponse(
            status_code=200,
            body=b'{"id":"111222333","username":"different_account"}',
        )

    instagram_transport.get.side_effect = [
        instagram_preflight_response,
        *instagram_get_responses,
    ]

    facebook_service = FacebookPublishingService(
        client=FacebookGraphClient(
            api_version="v24.0",
            transport=facebook_transport,
        )
    )

    instagram_service = InstagramPublishingService(
        graph_client=InstagramGraphClient(
            api_version="v24.0",
            transport=instagram_transport,
        )
    )

    polling_sleep = Mock()

    original_publish_image = instagram_service.publish_image

    def publish_image_without_real_sleep(
        *args,
        **kwargs,
    ) -> str:
        return original_publish_image(
            *args,
            **kwargs,
            sleep=polling_sleep,
        )

    monkeypatch.setattr(
        instagram_service,
        "publish_image",
        publish_image_without_real_sleep,
    )

    facebook_publisher = FacebookPublisher(
        account=facebook_account,
        credential_store=credentials,
        publishing_service=facebook_service,
    )

    provider_config = InstagramImageProviderConfig(
        provider_type=InstagramImageProviderType.FACEBOOK_BACKED,
    )

    provider_factory = InstagramImageProviderFactory()

    def create_instagram_publisher(
        account: Account,
        context: object,
    ) -> InstagramPublisher:
        assert isinstance(
            context,
            FacebookAssistedPublicationContext,
        )

        assert context.facebook_account == facebook_account
        assert context.receipt.account_id == facebook_account.id
        assert context.receipt.page_id == "123456789"
        assert context.receipt.photo_id == "1001"

        assert context.image_path.is_file()
        assert context.image_path != source_path

        with Image.open(context.image_path) as prepared_image:
            assert prepared_image.format == "JPEG"

        image_url_provider = provider_factory.create_for_publication(
            config=provider_config,
            account=context.facebook_account,
            receipt=context.receipt,
            credential_store=credentials,
            publishing_service=facebook_service,
            image_path=context.image_path,
        )

        return InstagramPublisher(
            account=account,
            credential_store=credentials,
            publishing_service=instagram_service,
            image_url_provider=image_url_provider,
        )

    router = PublisherRouter(
        publishers={
            PublishingDestination.FACEBOOK: facebook_publisher,
        },
        context_factories={
            PublishingDestination.INSTAGRAM: (
                create_instagram_publisher
            ),
        },
    )

    image_preparation = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles=DEFAULT_IMAGE_PROFILES,
        )
    )

    cleanup_failure = PermissionError(
        "Simulated prepared image cleanup failure."
    )

    cleanup_failure_destination = {
        "facebook-cleanup": PublishingDestination.FACEBOOK,
        "instagram-cleanup": PublishingDestination.INSTAGRAM,
    }.get(failure_stage)

    failed_cleanup_paths: list[Path] = []

    original_unlink = Path.unlink

    def unlink_with_cleanup_failure(
            path: Path,
            missing_ok: bool = False,
    ) -> None:
        if (
                cleanup_failure_destination is not None
                and path.parent == (
                output_directory
                / str(cleanup_failure_destination)
        )
                and path.is_file()
        ):
            failed_cleanup_paths.append(path)
            raise cleanup_failure

        original_unlink(
            path,
            missing_ok=missing_ok,
        )

    monkeypatch.setattr(
        Path,
        "unlink",
        unlink_with_cleanup_failure,
    )

    publications_file = (
        tmp_path / "history" / "publications.json"
    )

    publication_repository = JsonPublicationRepository(
        file_path=publications_file,
    )

    persistence_failure = OSError(
        "Simulated publication history write failure."
    )

    original_write_data = publication_repository._write_data
    write_attempts = 0

    def write_publication_data(data: list[dict]) -> None:
        nonlocal write_attempts

        write_attempts += 1

        if (
            failure_stage == "facebook-persistence"
            and write_attempts == 1
        ):
            raise persistence_failure

        if (
            failure_stage == "instagram-persistence"
            and write_attempts == 2
        ):
            raise persistence_failure

        original_write_data(data)

    publication_repository._write_data = Mock(
        side_effect=write_publication_data,
    )

    published_at = datetime(
        2026, 11, 28, 10, 0, 0,
        tzinfo=timezone.utc,
    )

    clock = Mock(spec=Clock)
    clock.now.return_value = published_at

    publish_post = PublishPost(
        publisher_router=router,
        publication_id_generator=UuidPublicationIdGenerator(),
        image_preparation_service=image_preparation,
        image_output_directory=output_directory,
        publication_repository=publication_repository,
        clock=clock,
        operation_snapshot_factory=lambda: PublicationOperationSnapshot(
            publisher_router=router.snapshot(),
            facebook_assisted_instagram=(
                provider_config.requires_publication_context()
            ),
        ),
    )

    plain_text = "Facebook and Instagram integration test"
    caption = plain_text

    rich_text: RichTextDocument | None = None

    if use_rich_text:
        plain_text = (
            "Čćžšđ\n"
            "First item\n"
            "Second item\n"
            "Visit our website"
        )

        rich_text = RichTextDocument(
            plain_text=plain_text,
            html=(
                "<body>"
                "<h2>Čćžšđ</h2>"
                "<ul>"
                "<li><strong>First item</strong></li>"
                "<li><em>Second item</em></li>"
                "</ul>"
                '<p>Visit <a href="https://example.com">'
                "our website</a></p>"
                "</body>"
            ),
        )

        caption = (
            "Čćžšđ\n"
            "• First item\n"
            "• Second item\n"
            "Visit our website (https://example.com)"
        )

    post = Post(
        text=plain_text,
        language=Language.ENGLISH,
        images=(ImageAttachment(path=source_path),),
        rich_text=rich_text,
    )

    progress = Mock()

    # Instagram is deliberately selected before Facebook.
    results = publish_post.execute(
        PublishRequest(
            post=post,
            accounts=(
                instagram_account,
                facebook_account,
            ),
        ),
        on_progress=progress,
    )

    # Verify production polling intervals without real waiting.
    assert polling_sleep.call_args_list == [
        call(2.0)
        for _ in range(expected_polling_delays)
    ]

    # Reload publication history from disk using a new repository.
    reloaded_repository = JsonPublicationRepository(
        file_path=publications_file,
    )

    facebook_publications = (
        reloaded_repository.recent_for_account(
            facebook_account
        )
    )

    instagram_publications = (
        reloaded_repository.recent_for_account(
            instagram_account
        )
    )

    expected_facebook_count = (
        0
        if failure_stage in {
            "facebook-upload",
            "facebook-persistence",
        }
        else 1
    )

    expected_instagram_count = (
        1
        if failure_stage in {
            None,
            "facebook-persistence",
            "facebook-cleanup",
            "instagram-cleanup",
            "instagram-ready-after-one-delay",
            "instagram-ready-after-two-delays",
        }
        else 0
    )

    assert len(facebook_publications) == expected_facebook_count
    assert len(instagram_publications) == expected_instagram_count

    stored_publications = (
        facebook_publications + instagram_publications
    )

    expected_publication_count = (
        expected_facebook_count + expected_instagram_count
    )

    expected_persistence_attempts = (
            expected_publication_count
            + int(
        failure_stage in {
            "facebook-persistence",
            "instagram-persistence",
        }
    )
    )

    assert clock.now.call_count == expected_persistence_attempts
    assert write_attempts == expected_persistence_attempts

    assert publications_file.exists() == (
        expected_publication_count > 0
    )

    # Every successful publication receives a unique identifier.
    assert len({
        publication.id
        for publication in stored_publications
    }) == expected_publication_count

    for publication in stored_publications:
        assert publication.published_at == published_at
        assert publication.post.text == plain_text
        assert publication.post.rich_text == rich_text
        assert publication.post.language == Language.ENGLISH
        assert len(publication.post.images) == 1

        stored_image_path = publication.post.images[0].path

        assert stored_image_path.is_file()
        assert stored_image_path != source_path

        assert stored_image_path.is_relative_to(
            publications_file.parent / "publication_images"
        )

        assert stored_image_path.read_bytes() == original_bytes

        assert (
            reloaded_repository.missing_images_for_publication(
                publication.id
            )
            == ()
        )

    for publication in facebook_publications:
        assert publication.account.id == facebook_account.id
        assert (
            publication.account.destination
            is PublishingDestination.FACEBOOK
        )

    for publication in instagram_publications:
        assert publication.account.id == instagram_account.id
        assert (
            publication.account.destination
            is PublishingDestination.INSTAGRAM
        )

    if publications_file.exists():
        history_content = publications_file.read_text(
            encoding="utf-8"
        )

        records = json.loads(history_content)

        assert len(records) == expected_publication_count

        # Publication history must not contain credentials
        # or temporary signed Facebook CDN URLs.
        assert facebook_token not in history_content
        assert instagram_token not in history_content
        assert signed_image_url not in history_content
        assert "fbcdn.net" not in history_content
        assert "sensitive-value" not in history_content

    # Atomic persistence must not leave temporary JSON files.
    assert not list(
        publications_file.parent.glob(".publications_*.tmp")
    )

    stored_image_paths = {
        publication.post.images[0].path
        for publication in stored_publications
    }

    actual_history_image_paths = {
        path
        for path in (
            publications_file.parent / "publication_images"
        ).rglob("*")
        if path.is_file()
    }

    # Failed persistence must not leave orphaned history images.
    assert actual_history_image_paths == stored_image_paths

    # Permanent history images survive temporary image cleanup.
    remaining_prepared_paths = {
        path
        for path in output_directory.rglob("*")
        if path.is_file()
    }

    if cleanup_failure_destination is not None:
        assert len(failed_cleanup_paths) == 1

        assert remaining_prepared_paths == {
            failed_cleanup_paths[0]
        }

        assert failed_cleanup_paths[0].is_file()

    else:
        assert failed_cleanup_paths == []
        assert remaining_prepared_paths == set()

    assert source_path.read_bytes() == original_bytes

    # Results preserve the original account selection order.
    assert len(results) == 2

    assert [result.account for result in results] == [
        instagram_account,
        facebook_account,
    ]

    if failure_stage == "facebook-upload":
        instagram_result = results[0]
        facebook_result = results[1]

        assert facebook_result.succeeded is False
        assert isinstance(
            facebook_result.error,
            FacebookApiError,
        )

        assert facebook_result.error.status_code == 400
        assert facebook_result.error.code == 100

        assert (
            "Sensitive Facebook upload error"
            not in str(facebook_result.error)
        )

        assert facebook_token not in str(
            facebook_result.error
        )

        assert instagram_result.succeeded is False
        assert isinstance(
            instagram_result.error,
            ValueError,
        )

        assert str(instagram_result.error) == (
            "The required Facebook photo was not published."
        )

        for result in results:
            assert result.cleanup_error is None
            assert result.persistence_error is None

        # Facebook executes first despite Instagram being selected first.
        assert progress.call_args_list == [
            call(facebook_result),
            call(instagram_result),
        ]

        # Preflight precedes the failed Facebook upload.
        assert [
                   request[0]
                   for request in http_requests.mock_calls
               ] == [
                   "facebook.get",
                   "facebook.post",
               ]

        facebook_transport.post.assert_called_once()
        facebook_transport.get.assert_called_once()
        facebook_transport.delete.assert_not_called()

        instagram_transport.post.assert_not_called()
        instagram_transport.get.assert_not_called()

        # Instagram credentials must not be accessed.
        credentials.get.assert_called_once_with(
            facebook_key
        )

        # No temporary files may survive the failed operation.
        assert not [
            path
            for path in output_directory.rglob("*")
            if path.is_file()
        ]

        assert source_path.read_bytes() == original_bytes

        return

    # Every Instagram attempt begins with an account identity check.
    instagram_preflight = (
        instagram_transport.get.call_args_list[0].kwargs
    )

    assert instagram_preflight["url"] == (
        "https://graph.facebook.com/"
        "v24.0/987654321?fields=id%2Cusername"
    )

    assert instagram_preflight["headers"]["Authorization"] == (
        f"Bearer {instagram_token}"
    )

    assert instagram_token not in instagram_preflight["url"]

    if failure_stage in {
        "instagram-preflight-expired",
        "instagram-preflight-mismatch",
    }:
        instagram_result = results[0]
        facebook_result = results[1]

        # A failed Instagram preflight must preserve Facebook success.
        assert facebook_result.succeeded is True
        assert facebook_result.error is None
        assert facebook_result.retry_eligible is False

        assert instagram_result.succeeded is False
        assert instagram_result.outcome_unknown is False
        assert instagram_result.retry_eligible is True

        if failure_stage == "instagram-preflight-expired":
            assert isinstance(
                instagram_result.error,
                InstagramApiError,
            )
            assert instagram_result.error.status_code == 400
            assert instagram_result.error.code == 190
        else:
            assert isinstance(
                instagram_result.error,
                InstagramAccountAccessError,
            )

        error_text = str(instagram_result.error)

        assert "Sensitive Instagram token error" not in error_text
        assert instagram_token not in error_text
        assert facebook_token not in error_text

        for result in results:
            assert result.cleanup_error is None
            assert result.persistence_error is None

        assert progress.call_args_list == [
            call(facebook_result),
            call(instagram_result),
        ]

        # No CDN lookup or Instagram write may follow a failed preflight.
        assert [
            request[0]
            for request in http_requests.mock_calls
        ] == [
            "facebook.get",
            "facebook.post",
            "instagram.get",
        ]

        facebook_transport.get.assert_called_once()
        facebook_transport.post.assert_called_once()
        facebook_transport.delete.assert_not_called()

        instagram_transport.get.assert_called_once()
        instagram_transport.post.assert_not_called()

        assert credentials.get.call_args_list == [
            call(facebook_key),
            call(instagram_key),
        ]

        return

    if failure_stage in {
        "facebook-cdn-api",
        "facebook-cdn-untrusted",
        "facebook-cdn-empty",
    }:
        instagram_result = results[0]
        facebook_result = results[1]

        # Facebook publication already succeeded.
        assert facebook_result.succeeded is True
        assert facebook_result.error is None

        # Instagram cannot publish without a trusted image URL.
        assert instagram_result.succeeded is False

        if failure_stage == "facebook-cdn-api":
            assert isinstance(
                instagram_result.error,
                FacebookApiError,
            )

            assert instagram_result.error.status_code == 400
            assert instagram_result.error.code == 100

            assert (
                    "Sensitive Facebook CDN lookup error"
                    not in str(instagram_result.error)
            )
        else:
            assert isinstance(
                instagram_result.error,
                ValueError,
            )

            assert str(instagram_result.error) == (
                "Facebook did not return a valid image URL."
            )

        error_text = str(instagram_result.error)

        assert facebook_token not in error_text
        assert instagram_token not in error_text
        assert "sensitive-value" not in error_text
        assert "fbcdn.net.example.com" not in error_text

        for result in results:
            assert result.cleanup_error is None
            assert result.persistence_error is None

        assert progress.call_args_list == [
            call(facebook_result),
            call(instagram_result),
        ]

        # Both account preflights precede the failed CDN lookup.
        assert [
                   request[0]
                   for request in http_requests.mock_calls
               ] == [
                   "facebook.get",
                   "facebook.post",
                   "instagram.get",
                   "facebook.get",
               ]

        facebook_transport.post.assert_called_once()
        assert facebook_transport.get.call_count == 2

        # Never delete the successfully published Facebook photo.
        facebook_transport.delete.assert_not_called()

        # Only the read-only Instagram preflight is permitted.
        instagram_transport.post.assert_not_called()
        instagram_transport.get.assert_called_once()

        assert credentials.get.call_args_list == [
            call(facebook_key),
            call(instagram_key),
            call(facebook_key),
        ]

        assert not [
            path
            for path in output_directory.rglob("*")
            if path.is_file()
        ]

        assert source_path.read_bytes() == original_bytes

        return

    if failure_stage in {
        "instagram-container-create",
        "instagram-container-error",
        "instagram-container-expired",
        "instagram-media-publish",
        "instagram-polling-exhausted",
    }:
        instagram_result = results[0]
        facebook_result = results[1]

        # Instagram failure must not invalidate Facebook success.
        assert facebook_result.succeeded is True
        assert facebook_result.error is None

        assert instagram_result.succeeded is False

        if failure_stage in {
            "instagram-container-create",
            "instagram-media-publish",
        }:
            assert isinstance(
                instagram_result.error,
                InstagramApiError,
            )

            assert instagram_result.error.status_code == 400
            assert instagram_result.error.code == 100

        else:
            assert isinstance(
                instagram_result.error,
                ValueError,
            )

            if failure_stage == "instagram-polling-exhausted":
                assert str(instagram_result.error) == (
                    "Instagram media container must have FINISHED "
                    "status before publishing. "
                    "Instagram media container remains IN_PROGRESS "
                    "after 3 status checks."
                )
            else:
                expected_status = (
                    "ERROR"
                    if failure_stage == "instagram-container-error"
                    else "EXPIRED"
                )

                assert (
                        "Instagram media container processing failed: "
                        f"{expected_status}."
                        in str(instagram_result.error)
                )

        # Sensitive API information must not escape.
        error_text = str(instagram_result.error)

        assert "Sensitive Instagram API error" not in error_text
        assert facebook_token not in error_text
        assert instagram_token not in error_text
        assert signed_image_url not in error_text

        for result in results:
            assert result.cleanup_error is None
            assert result.persistence_error is None

        assert progress.call_args_list == [
            call(facebook_result),
            call(instagram_result),
        ]

        expected_requests = [
            "facebook.get",
            "facebook.post",
            "instagram.get",
            "facebook.get",
            "instagram.post",
        ]

        if failure_stage in {
            "instagram-container-error",
            "instagram-container-expired",
        }:
            expected_requests.append("instagram.get")

        elif failure_stage == "instagram-polling-exhausted":
            expected_requests.extend(
                ["instagram.get"] * 3
            )

            assert instagram_transport.get.call_count == 4

            assert polling_sleep.call_args_list == [
                call(2.0),
                call(2.0),
            ]

        elif failure_stage == "instagram-media-publish":
            expected_requests.extend(
                [
                    "instagram.get",
                    "instagram.get",
                    "instagram.post",
                ]
            )

        assert [
            request[0]
            for request in http_requests.mock_calls
        ] == expected_requests

        facebook_transport.post.assert_called_once()
        assert facebook_transport.get.call_count == 2

        # The visible Facebook publication must remain intact.
        facebook_transport.delete.assert_not_called()

        instagram_create = (
            instagram_transport.post.call_args_list[0].kwargs
        )

        assert instagram_create["url"] == (
            "https://graph.facebook.com/"
            "v24.0/987654321/media"
        )

        assert parse_qs(
            instagram_create["body"].decode("utf-8")
        ) == {
            "image_url": [signed_image_url],
            "caption": [caption],
        }

        if failure_stage == "instagram-media-publish":
            instagram_publish = (
                instagram_transport.post.call_args_list[1].kwargs
            )

            assert instagram_publish["url"] == (
                "https://graph.facebook.com/"
                "v24.0/987654321/media_publish"
            )

            assert parse_qs(
                instagram_publish["body"].decode("utf-8")
            ) == {
                "creation_id": ["2001"],
            }

        else:
            instagram_transport.post.assert_called_once()

        for request in instagram_transport.post.call_args_list:
            assert request.kwargs["headers"]["Authorization"] == (
                f"Bearer {instagram_token}"
            )

        for request in instagram_transport.get.call_args_list[1:]:
            assert request.kwargs["url"] == (
                "https://graph.facebook.com/"
                "v24.0/2001?fields=status_code"
            )

            assert request.kwargs["headers"]["Authorization"] == (
                f"Bearer {instagram_token}"
            )

        assert credentials.get.call_args_list == [
            call(facebook_key),
            call(instagram_key),
            call(facebook_key),
        ]

        # Temporary files must be removed after every failure.
        assert not [
            path
            for path in output_directory.rglob("*")
            if path.is_file()
        ]

        assert source_path.read_bytes() == original_bytes

        return

    for result in results:
        assert result.succeeded is True
        assert result.error is None

        cleanup_should_fail = (
                cleanup_failure_destination is not None
                and result.account.destination
                is cleanup_failure_destination
        )

        if cleanup_should_fail:
            assert result.cleanup_error is cleanup_failure
        else:
            assert result.cleanup_error is None

        persistence_should_fail = (
                (
                        failure_stage == "facebook-persistence"
                        and result.account == facebook_account
                )
                or (
                        failure_stage == "instagram-persistence"
                        and result.account == instagram_account
                )
        )

        if persistence_should_fail:
            assert result.persistence_error is persistence_failure
        else:
            assert result.persistence_error is None

    # Progress reflects the actual dependency execution order.
    assert progress.call_args_list == [
        call(results[1]),
        call(results[0]),
    ]

    # Verify the complete cross-platform HTTP sequence.
    assert [
               request[0]
               for request in http_requests.mock_calls
           ] == [
               "facebook.get",
               "facebook.post",
               "instagram.get",
               "facebook.get",
               "instagram.post",
               *(["instagram.get"] * (expected_polling_delays + 2)),
               "instagram.post",
           ]

    assert instagram_transport.get.call_count == (
            expected_polling_delays + 3
    )

    facebook_upload = facebook_transport.post.call_args.kwargs

    assert facebook_upload["url"] == (
        "https://graph.facebook.com/"
        "v24.0/123456789/photos"
    )

    assert facebook_upload["headers"]["Authorization"] == (
        f"Bearer {facebook_token}"
    )

    assert facebook_upload["headers"]["Content-Type"].startswith(
        "multipart/form-data;"
    )

    assert b"facebook-photo.jpg" in facebook_upload["body"]
    assert caption.encode("utf-8") in facebook_upload["body"]

    assert (
        b'name="published"\r\n\r\ntrue\r\n'
        in facebook_upload["body"]
    )

    facebook_lookup = facebook_transport.get.call_args.kwargs

    assert facebook_lookup["url"] == (
        "https://graph.facebook.com/"
        "v24.0/1001?fields=images"
    )

    assert facebook_lookup["headers"]["Authorization"] == (
        f"Bearer {facebook_token}"
    )

    instagram_create = (
        instagram_transport.post.call_args_list[0].kwargs
    )

    assert instagram_create["url"] == (
        "https://graph.facebook.com/"
        "v24.0/987654321/media"
    )

    assert parse_qs(
        instagram_create["body"].decode("utf-8")
    ) == {
        "image_url": [signed_image_url],
        "caption": [caption],
    }

    for request in instagram_transport.get.call_args_list[1:]:
        assert request.kwargs["url"] == (
            "https://graph.facebook.com/"
            "v24.0/2001?fields=status_code"
        )

        assert request.kwargs["headers"]["Authorization"] == (
            f"Bearer {instagram_token}"
        )

    instagram_publish = (
        instagram_transport.post.call_args_list[1].kwargs
    )

    assert instagram_publish["url"] == (
        "https://graph.facebook.com/"
        "v24.0/987654321/media_publish"
    )

    assert parse_qs(
        instagram_publish["body"].decode("utf-8")
    ) == {
        "creation_id": ["2001"],
    }

    for request in instagram_transport.post.call_args_list:
        assert request.kwargs["headers"]["Authorization"] == (
            f"Bearer {instagram_token}"
        )

        assert request.kwargs["headers"]["Content-Type"] == (
            "application/x-www-form-urlencoded"
        )

    # Each platform uses its own credentials.
    assert credentials.get.call_args_list == [
        call(facebook_key),
        call(instagram_key),
        call(facebook_key),
    ]

    for request in http_requests.mock_calls:
        url = request.kwargs["url"]

        assert facebook_token not in url
        assert instagram_token not in url

    # The successfully published Facebook photo remains visible.
    facebook_transport.delete.assert_not_called()

    # Explicitly remove files left by the simulated cleanup failure.
    for failed_path in failed_cleanup_paths:
        original_unlink(
            failed_path,
            missing_ok=True,
        )

    # All temporary images are now removed.
    assert not [
        path
        for path in output_directory.rglob("*")
        if path.is_file()
    ]

    # Permanent publication images remain intact.
    for stored_image_path in stored_image_paths:
        assert stored_image_path.is_file()
        assert stored_image_path.read_bytes() == original_bytes

    # The original source image remains unchanged.
    assert source_path.read_bytes() == original_bytes