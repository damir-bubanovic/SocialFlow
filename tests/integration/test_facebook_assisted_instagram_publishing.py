"""Integration tests for Facebook-assisted Instagram publishing."""

import json
from pathlib import Path
from urllib.parse import parse_qs
from unittest.mock import Mock, call

import pytest
from PIL import Image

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
from socialflow.modules.posts.models.publish_request import PublishRequest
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


@pytest.mark.parametrize(
    "failure_stage",
    [
        None,
        "facebook-upload",
        "facebook-cdn-api",
        "facebook-cdn-untrusted",
        "facebook-cdn-empty",
        "instagram-container-create",
        "instagram-container-error",
        "instagram-container-expired",
        "instagram-media-publish",
    ],
    ids=[
        "successful-publishing",
        "facebook-upload-failure",
        "facebook-cdn-api-failure",
        "facebook-cdn-untrusted-url",
        "facebook-cdn-empty-images",
        "instagram-container-creation-failure",
        "instagram-container-processing-error",
        "instagram-container-expired",
        "instagram-media-publishing-failure",
    ],
)
def test_facebook_assisted_instagram_publishing_pipeline(
    tmp_path: Path,
    failure_stage: str | None,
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
    instagram_key = InstagramCredentialKeys.access_token(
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

    instagram_transport.get.side_effect = [
        InstagramHttpResponse(
            status_code=200,
            body=b'{"status_code":"FINISHED"}',
        ),
        InstagramHttpResponse(
            status_code=200,
            body=b'{"status_code":"FINISHED"}',
        ),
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
        instagram_transport.get.side_effect = [
            InstagramHttpResponse(
                status_code=200,
                body=b'{"status_code":"ERROR"}',
            ),
        ]

    elif failure_stage == "instagram-container-expired":
        instagram_transport.get.side_effect = [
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

    publish_post = PublishPost(
        publisher_router=router,
        publication_id_generator=Mock(),
        image_preparation_service=image_preparation,
        image_output_directory=output_directory,
        operation_snapshot_factory=lambda: PublicationOperationSnapshot(
            publisher_router=router.snapshot(),
            facebook_assisted_instagram=(
                provider_config.requires_publication_context()
            ),
        ),
    )

    caption = "Facebook and Instagram integration test"

    post = Post(
        text=caption,
        language=Language.ENGLISH,
        images=(ImageAttachment(path=source_path),),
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

        # Only the failed Facebook upload reaches HTTP transport.
        assert [
            request[0]
            for request in http_requests.mock_calls
        ] == [
            "facebook.post",
        ]

        facebook_transport.post.assert_called_once()
        facebook_transport.get.assert_not_called()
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

        # Facebook upload and CDN lookup are the only HTTP requests.
        assert [
                   request[0]
                   for request in http_requests.mock_calls
               ] == [
                   "facebook.post",
                   "facebook.get",
               ]

        facebook_transport.post.assert_called_once()
        facebook_transport.get.assert_called_once()

        # Never delete the successfully published Facebook photo.
        facebook_transport.delete.assert_not_called()

        # No Instagram API requests are permitted.
        instagram_transport.post.assert_not_called()
        instagram_transport.get.assert_not_called()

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
            "facebook.post",
            "facebook.get",
            "instagram.post",
        ]

        if failure_stage in {
            "instagram-container-error",
            "instagram-container-expired",
        }:
            expected_requests.append("instagram.get")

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
        facebook_transport.get.assert_called_once()

        # The visible Facebook publication must remain intact.
        facebook_transport.delete.assert_not_called()

        instagram_create = (
            instagram_transport.post.call_args_list[0].kwargs
        )

        assert instagram_create["url"] == (
            "https://graph.instagram.com/"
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
                "https://graph.instagram.com/"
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

        for request in instagram_transport.get.call_args_list:
            assert request.kwargs["url"] == (
                "https://graph.instagram.com/"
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
        assert result.succeeded is True
        assert result.error is None
        assert result.cleanup_error is None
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
        "facebook.post",
        "facebook.get",
        "instagram.post",
        "instagram.get",
        "instagram.get",
        "instagram.post",
    ]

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
        "https://graph.instagram.com/"
        "v24.0/987654321/media"
    )

    assert parse_qs(
        instagram_create["body"].decode("utf-8")
    ) == {
        "image_url": [signed_image_url],
        "caption": [caption],
    }

    for request in instagram_transport.get.call_args_list:
        assert request.kwargs["url"] == (
            "https://graph.instagram.com/"
            "v24.0/2001?fields=status_code"
        )

        assert request.kwargs["headers"]["Authorization"] == (
            f"Bearer {instagram_token}"
        )

    instagram_publish = (
        instagram_transport.post.call_args_list[1].kwargs
    )

    assert instagram_publish["url"] == (
        "https://graph.instagram.com/"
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

    # All temporary images are removed.
    assert not [
        path
        for path in output_directory.rglob("*")
        if path.is_file()
    ]

    # The original source image remains unchanged.
    assert source_path.read_bytes() == original_bytes