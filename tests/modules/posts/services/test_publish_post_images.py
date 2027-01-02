"""PublishPost images tests."""

import pytest
from datetime import datetime
from pathlib import Path
from PIL import Image
from socialflow.modules.posts.services.image_preparation_service import (
    ImagePreparationService,
)
from socialflow.modules.posts.services.image_processor import ImageDimensions
from socialflow.modules.posts.services.image_profile import ImageProfile
from socialflow.modules.posts.services.image_profile_provider import (
    ImageProfileProvider,
)
from socialflow.modules.posts.services.errors import (
    ImagePreparationNotConfiguredError,
)
from socialflow.modules.posts.services.prepared_post import PreparedPost
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.services.publisher import Publisher
from socialflow.modules.posts.services.publisher_router import PublisherRouter
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.modules.posts.models.post import Post
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.models.publish_request import PublishRequest
from socialflow.modules.posts.repositories.in_memory_publication_repository import (
    InMemoryPublicationRepository,
)

from tests.modules.posts.services.publish_post_helpers import (
    FailingPublisher,
    FixedClock,
    InspectingPublisher,
    RecordingPublisher,
    create_publication_id_generator,
)


def test_publish_post_prepares_images_for_destination(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"

    image = Image.new(
        "RGB",
        (1600, 900),
    )
    image.save(source_path)

    attachment = ImageAttachment(
        path=source_path,
    )

    publisher = RecordingPublisher()

    router = PublisherRouter(
        {
            PublishingDestination.INSTAGRAM: publisher,
        }
    )

    profile_provider = ImageProfileProvider(
        profiles={
            PublishingDestination.INSTAGRAM: ImageProfile(
                maximum_dimensions=ImageDimensions(
                    width=800,
                    height=800,
                ),
                output_format="JPEG",
            ),
        }
    )

    service = PublishPost(
        publisher_router=router,
        publication_id_generator=create_publication_id_generator(),
        image_preparation_service=ImagePreparationService(
            profile_provider=profile_provider,
        ),
        image_output_directory=tmp_path / "prepared",
    )

    post = Post(
        text="Post with image",
        language=Language.ENGLISH,
        images=(attachment,),
    )

    account = Account(
        name="Main Instagram",
        destination=PublishingDestination.INSTAGRAM,
    )

    request = PublishRequest(
        post=post,
        accounts=(account,),
    )

    service.execute(request)

    assert len(publisher.published_posts) == 1

    prepared_post = publisher.published_posts[0]

    assert prepared_post.source is post
    assert len(prepared_post.images) == 1

    prepared_image = prepared_post.images[0]

    assert prepared_image.source is attachment
    assert (
        prepared_image.destination
        == PublishingDestination.INSTAGRAM
    )

    assert prepared_image.path == (
        tmp_path
        / "prepared"
        / "instagram"
        / "source-instagram-1.jpg"
    )

    assert not prepared_image.path.exists()

    with Image.open(source_path) as original:
        assert original.size == (1600, 900)
        assert original.format == "PNG"


def test_publish_post_prepares_image_separately_for_each_destination(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"

    image = Image.new(
        "RGB",
        (1600, 900),
    )
    image.save(source_path)

    attachment = ImageAttachment(
        path=source_path,
    )

    facebook_publisher = RecordingPublisher()
    instagram_publisher = RecordingPublisher()

    router = PublisherRouter(
        {
            PublishingDestination.FACEBOOK: facebook_publisher,
            PublishingDestination.INSTAGRAM: instagram_publisher,
        }
    )

    profile_provider = ImageProfileProvider(
        profiles={
            PublishingDestination.FACEBOOK: ImageProfile(
                maximum_dimensions=ImageDimensions(
                    width=1200,
                    height=1200,
                ),
                output_format="JPEG",
            ),
            PublishingDestination.INSTAGRAM: ImageProfile(
                maximum_dimensions=ImageDimensions(
                    width=800,
                    height=800,
                ),
                output_format="JPEG",
            ),
        }
    )

    service = PublishPost(
        publisher_router=router,
        publication_id_generator=create_publication_id_generator(),
        image_preparation_service=ImagePreparationService(
            profile_provider=profile_provider,
        ),
        image_output_directory=tmp_path / "prepared",
    )

    post = Post(
        text="Post for multiple destinations",
        language=Language.ENGLISH,
        images=(attachment,),
    )

    request = PublishRequest(
        post=post,
        accounts=(
            Account(
                name="Main Facebook",
                destination=PublishingDestination.FACEBOOK,
            ),
            Account(
                name="Main Instagram",
                destination=PublishingDestination.INSTAGRAM,
            ),
        ),
    )

    service.execute(request)

    assert len(facebook_publisher.published_posts) == 1
    assert len(instagram_publisher.published_posts) == 1

    facebook_post = facebook_publisher.published_posts[0]
    instagram_post = instagram_publisher.published_posts[0]

    assert facebook_post.source is post
    assert instagram_post.source is post

    assert len(facebook_post.images) == 1
    assert len(instagram_post.images) == 1

    facebook_image = facebook_post.images[0]
    instagram_image = instagram_post.images[0]

    assert facebook_image.destination == PublishingDestination.FACEBOOK
    assert instagram_image.destination == PublishingDestination.INSTAGRAM

    assert facebook_image.path == (
        tmp_path
        / "prepared"
        / "facebook"
        / "source-facebook-1.jpg"
    )

    assert instagram_image.path == (
        tmp_path
        / "prepared"
        / "instagram"
        / "source-instagram-1.jpg"
    )

    assert not facebook_image.path.exists()
    assert not instagram_image.path.exists()

    with Image.open(source_path) as original:
        assert original.size == (1600, 900)
        assert original.format == "PNG"


def test_publish_post_rejects_images_without_preparation_configuration(
    tmp_path: Path,
) -> None:
    image_path = tmp_path / "source.jpg"

    image = Image.new(
        "RGB",
        (800, 600),
    )
    image.save(image_path)

    attachment = ImageAttachment(
        path=image_path,
    )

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
        text="Post with image",
        language=Language.ENGLISH,
        images=(attachment,),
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
        ImagePreparationNotConfiguredError,
        match=(
            "Image preparation must be configured "
            "before publishing images."
        ),
    ):
        service.execute(request)

    assert publisher.published_posts == []


def test_publish_post_cleans_prepared_images_when_publisher_fails(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"

    image = Image.new(
        "RGB",
        (1600, 900),
    )
    image.save(source_path)

    attachment = ImageAttachment(
        path=source_path,
    )

    router = PublisherRouter(
        {
            PublishingDestination.INSTAGRAM: FailingPublisher(),
        }
    )

    profile_provider = ImageProfileProvider(
        profiles={
            PublishingDestination.INSTAGRAM: ImageProfile(
                maximum_dimensions=ImageDimensions(
                    width=800,
                    height=800,
                ),
                output_format="JPEG",
            ),
        }
    )

    service = PublishPost(
        publisher_router=router,
        publication_id_generator=create_publication_id_generator(),
        image_preparation_service=ImagePreparationService(
            profile_provider=profile_provider,
        ),
        image_output_directory=tmp_path / "prepared",
    )

    post = Post(
        text="Post with image",
        language=Language.ENGLISH,
        images=(attachment,),
    )

    request = PublishRequest(
        post=post,
        accounts=(
            Account(
                name="Main Instagram",
                destination=PublishingDestination.INSTAGRAM,
            ),
        ),
    )

    prepared_path = (
        tmp_path
        / "prepared"
        / "instagram"
        / "source-instagram-1.jpg"
    )

    results = service.execute(request)

    assert len(results) == 1
    assert results[0].account is request.accounts[0]
    assert not results[0].succeeded
    assert isinstance(results[0].error, RuntimeError)
    assert str(results[0].error) == "Publishing failed."

    assert not prepared_path.exists()
    assert source_path.exists()


def test_prepared_image_exists_during_publish_and_is_cleaned_afterward(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"

    image = Image.new(
        "RGB",
        (1600, 900),
    )
    image.save(source_path)

    attachment = ImageAttachment(
        path=source_path,
    )

    publisher = InspectingPublisher()

    router = PublisherRouter(
        {
            PublishingDestination.INSTAGRAM: publisher,
        }
    )

    profile_provider = ImageProfileProvider(
        profiles={
            PublishingDestination.INSTAGRAM: ImageProfile(
                maximum_dimensions=ImageDimensions(
                    width=800,
                    height=800,
                ),
                output_format="JPEG",
            ),
        }
    )

    service = PublishPost(
        publisher_router=router,
        publication_id_generator=create_publication_id_generator(),
        image_preparation_service=ImagePreparationService(
            profile_provider=profile_provider,
        ),
        image_output_directory=tmp_path / "prepared",
    )

    post = Post(
        text="Post with image",
        language=Language.ENGLISH,
        images=(attachment,),
    )

    request = PublishRequest(
        post=post,
        accounts=(
            Account(
                name="Main Instagram",
                destination=PublishingDestination.INSTAGRAM,
            ),
        ),
    )

    prepared_path = (
        tmp_path
        / "prepared"
        / "instagram"
        / "source-instagram-1.jpg"
    )

    results = service.execute(request)

    assert len(results) == 1
    assert results[0].succeeded is True
    assert results[0].error is None
    assert results[0].cleanup_error is None

    assert publisher.image_existed_during_publish
    assert publisher.image_size == (800, 450)
    assert publisher.image_format == "JPEG"

    assert not prepared_path.exists()
    assert source_path.exists()


def test_image_preparation_failure_does_not_stop_other_accounts(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"

    image = Image.new("RGB", (800, 600))
    image.save(source_path)

    attachment = ImageAttachment(path=source_path)

    instagram_account = Account(
        name="Failing Instagram",
        destination=PublishingDestination.INSTAGRAM,
    )

    facebook_account = Account(
        name="Working Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    facebook_publisher = RecordingPublisher()

    router = PublisherRouter(
        publishers={
            PublishingDestination.FACEBOOK: facebook_publisher,
            PublishingDestination.INSTAGRAM: RecordingPublisher(),
        },
    )

    class FailingImagePreparationService(ImagePreparationService):
        def prepare_all(
            self,
            attachments,
            destination,
            output_directory,
        ):
            if destination == PublishingDestination.INSTAGRAM:
                raise RuntimeError("Image preparation failed.")

            return super().prepare_all(
                attachments=attachments,
                destination=destination,
                output_directory=output_directory,
            )

    profile_provider = ImageProfileProvider(
        profiles={
            PublishingDestination.FACEBOOK: ImageProfile(
                maximum_dimensions=ImageDimensions(
                    width=800,
                    height=800,
                ),
                output_format="JPEG",
            ),
            PublishingDestination.INSTAGRAM: ImageProfile(
                maximum_dimensions=ImageDimensions(
                    width=800,
                    height=800,
                ),
                output_format="JPEG",
            ),
        }
    )

    service = PublishPost(
        publisher_router=router,
        publication_id_generator=create_publication_id_generator(),
        image_preparation_service=FailingImagePreparationService(
            profile_provider=profile_provider,
        ),
        image_output_directory=tmp_path / "prepared",
    )

    post = Post(
        text="Testing image preparation failure",
        language=Language.ENGLISH,
        images=(attachment,),
    )

    results = service.execute(
        PublishRequest(
            post=post,
            accounts=(instagram_account, facebook_account),
        )
    )

    assert len(results) == 2

    instagram_result, facebook_result = results

    assert instagram_result.account is instagram_account
    assert instagram_result.succeeded is False
    assert isinstance(instagram_result.error, RuntimeError)
    assert str(instagram_result.error) == "Image preparation failed."

    assert facebook_result.account is facebook_account
    assert facebook_result.succeeded is True
    assert facebook_result.error is None

    assert len(facebook_publisher.published_posts) == 1
    assert facebook_publisher.published_posts[0].source is post

    assert source_path.exists()
    assert not (
        tmp_path
        / "prepared"
        / "facebook"
        / "source-facebook-1.jpg"
    ).exists()


def test_cleanup_failure_does_not_stop_other_accounts(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"
    Image.new("RGB", (800, 600)).save(source_path)

    class FailingCleanupService(ImagePreparationService):
        def __init__(
                self,
                image_profile_provider: ImageProfileProvider,
        ) -> None:
            super().__init__(image_profile_provider)
            self.cleanup_calls = 0

        def cleanup(
            self,
            prepared_images,
        ) -> None:
            self.cleanup_calls += 1

            if self.cleanup_calls == 1:
                raise PermissionError("Unable to remove prepared image")

            super().cleanup(prepared_images)

    profile_provider = ImageProfileProvider(
        profiles={
            PublishingDestination.FACEBOOK: ImageProfile(
                maximum_dimensions=ImageDimensions(
                    width=800,
                    height=800,
                ),
                output_format="JPEG",
            ),
        }
    )

    image_service = FailingCleanupService(
        image_profile_provider=profile_provider,
    )

    publisher = RecordingPublisher()

    service = PublishPost(
        publisher_router=PublisherRouter(
            {
                PublishingDestination.FACEBOOK: publisher,
            }
        ),
        publication_id_generator=create_publication_id_generator(),
        image_preparation_service=image_service,
        image_output_directory=tmp_path / "prepared",
    )

    first_account = Account(
        name="First Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    second_account = Account(
        name="Second Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    post = Post(
        text="Testing cleanup failure handling",
        language=Language.ENGLISH,
        images=(ImageAttachment(path=source_path),),
    )

    results = service.execute(
        PublishRequest(
            post=post,
            accounts=(first_account, second_account),
        )
    )

    assert len(results) == 2

    assert results[0].account is first_account
    assert results[0].succeeded is True
    assert results[0].error is None

    assert results[1].account is second_account
    assert results[1].succeeded
    assert results[1].error is None

    assert len(publisher.published_posts) == 2
    assert image_service.cleanup_calls == 2
    assert source_path.is_file()


def test_publishing_error_is_preserved_when_cleanup_also_fails(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"
    Image.new("RGB", (800, 600)).save(source_path)

    class FailingCleanupService(ImagePreparationService):
        def __init__(
                self,
                image_profile_provider: ImageProfileProvider,
        ) -> None:
            super().__init__(image_profile_provider)
            self.cleanup_calls = 0

        def cleanup(
                self,
                prepared_images,
        ) -> None:
            self.cleanup_calls += 1

            if self.cleanup_calls == 1:
                raise PermissionError("Cleanup failed.")

            super().cleanup(prepared_images)

    profile_provider = ImageProfileProvider(
        profiles={
            PublishingDestination.FACEBOOK: ImageProfile(
                maximum_dimensions=ImageDimensions(
                    width=800,
                    height=800,
                ),
                output_format="JPEG",
            ),
            PublishingDestination.WORDPRESS: ImageProfile(
                maximum_dimensions=ImageDimensions(
                    width=800,
                    height=800,
                ),
                output_format="JPEG",
            ),
        }
    )

    image_service = FailingCleanupService(
        image_profile_provider=profile_provider,
    )

    facebook_account = Account(
        name="Failing Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    wordpress_account = Account(
        name="Working WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    wordpress_publisher = RecordingPublisher()

    service = PublishPost(
        publisher_router=PublisherRouter(
            {
                PublishingDestination.FACEBOOK: FailingPublisher(),
                PublishingDestination.WORDPRESS: wordpress_publisher,
            }
        ),
        publication_id_generator=create_publication_id_generator(),
        image_preparation_service=image_service,
        image_output_directory=tmp_path / "prepared",
    )

    post = Post(
        text="Testing publishing and cleanup failures",
        language=Language.ENGLISH,
        images=(ImageAttachment(path=source_path),),
    )

    results = service.execute(
        PublishRequest(
            post=post,
            accounts=(facebook_account, wordpress_account),
        )
    )

    assert len(results) == 2

    assert results[0].account is facebook_account
    assert results[0].succeeded is False
    assert isinstance(results[0].error, RuntimeError)
    assert str(results[0].error) == "Publishing failed."
    assert isinstance(results[0].cleanup_error, PermissionError)
    assert str(results[0].cleanup_error) == "Cleanup failed."

    assert results[1].account is wordpress_account
    assert results[1].succeeded is True
    assert results[1].error is None

    assert len(wordpress_publisher.published_posts) == 1
    assert source_path.is_file()


def test_persistence_error_is_preserved_when_cleanup_also_fails(
    tmp_path: Path,
    caplog,
) -> None:
    """Both local failures remain visible after successful publishing."""
    source_path = tmp_path / "source.png"
    Image.new("RGB", (800, 600)).save(source_path)

    class FailingCleanupService(ImagePreparationService):
        def cleanup(
            self,
            prepared_images,
        ) -> None:
            raise PermissionError("Cleanup failed.")

    class FailingPublicationRepository(InMemoryPublicationRepository):
        def add(self, publication) -> None:
            raise OSError("Publication history storage failed.")

    profile_provider = ImageProfileProvider(
        profiles={
            PublishingDestination.FACEBOOK: ImageProfile(
                maximum_dimensions=ImageDimensions(
                    width=800,
                    height=800,
                ),
                output_format="JPEG",
            ),
        }
    )

    image_service = FailingCleanupService(
        profile_provider,
    )
    repository = FailingPublicationRepository()
    publisher = RecordingPublisher()

    service = PublishPost(
        publisher_router=PublisherRouter(
            {
                PublishingDestination.FACEBOOK: publisher,
            }
        ),
        publication_id_generator=create_publication_id_generator(),
        image_preparation_service=image_service,
        image_output_directory=tmp_path / "prepared",
        publication_repository=repository,
        clock=FixedClock(datetime(2026, 10, 5, 21, 0)),
    )

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    post = Post(
        text="Testing persistence and cleanup failures",
        language=Language.ENGLISH,
        images=(ImageAttachment(path=source_path),),
    )

    results = service.execute(
        PublishRequest(
            post=post,
            accounts=(account,),
        )
    )

    assert len(results) == 1
    assert results[0].account is account

    # Remote publishing succeeded despite both local failures.
    assert results[0].succeeded is True
    assert results[0].error is None

    assert isinstance(results[0].persistence_error, OSError)
    assert str(results[0].persistence_error) == (
        "Publication history storage failed."
    )

    assert isinstance(results[0].cleanup_error, PermissionError)
    assert str(results[0].cleanup_error) == "Cleanup failed."

    assert "Publication history persistence failed" in caplog.text
    assert "Failed to clean up prepared images" in caplog.text

    assert "exception=OSError" in caplog.text
    assert "exception=PermissionError" in caplog.text
    assert "source=test_publish_post_images.py:" in caplog.text

    assert "category=" not in caplog.text
    assert "reason=" not in caplog.text

    assert "Publication history storage failed." not in caplog.text
    assert "Cleanup failed." not in caplog.text
    assert account.name not in caplog.text
    assert str(account.id.value) not in caplog.text
    assert str(tmp_path) not in caplog.text
    assert "Traceback" not in caplog.text

    assert all(
        record.exc_info is None
        for record in caplog.records
    )

    assert len(publisher.published_posts) == 1
    assert publisher.published_posts[0].source is post

    assert repository.recent_for_account(account) == ()
    assert source_path.is_file()


def test_cleanup_failure_does_not_change_successful_publication(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"
    Image.new("RGB", (800, 600)).save(source_path)

    class FailingCleanupService(ImagePreparationService):
        def cleanup(
            self,
            prepared_images,
        ) -> None:
            raise PermissionError("Cleanup failed.")

    profile_provider = ImageProfileProvider(
        profiles={
            PublishingDestination.FACEBOOK: ImageProfile(
                maximum_dimensions=ImageDimensions(
                    width=800,
                    height=800,
                ),
                output_format="JPEG",
            ),
        }
    )

    image_service = FailingCleanupService(
        profile_provider=profile_provider,
    )

    publisher = RecordingPublisher()

    service = PublishPost(
        publisher_router=PublisherRouter(
            {
                PublishingDestination.FACEBOOK: publisher,
            }
        ),
        publication_id_generator=create_publication_id_generator(),
        image_preparation_service=image_service,
        image_output_directory=tmp_path / "prepared",
    )

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    post = Post(
        text="Testing cleanup after successful publishing",
        language=Language.ENGLISH,
        images=(ImageAttachment(path=source_path),),
    )

    results = service.execute(
        PublishRequest(
            post=post,
            accounts=(account,),
        )
    )

    assert len(results) == 1
    assert results[0].account is account

    # Publishing succeeded even though cleanup failed.
    assert results[0].succeeded is True
    assert results[0].error is None
    assert isinstance(results[0].cleanup_error, PermissionError)
    assert str(results[0].cleanup_error) == "Cleanup failed."

    assert len(publisher.published_posts) == 1
    assert source_path.is_file()


@pytest.mark.parametrize(
    "interruption_type",
    [KeyboardInterrupt, SystemExit],
)
@pytest.mark.parametrize(
    "cleanup_fails",
    [False, True],
)
@pytest.mark.parametrize(
    "previous_account_succeeded",
    [False, True],
)
def test_publish_post_preserves_interruption_during_cleanup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    interruption_type: type[BaseException],
    cleanup_fails: bool,
    previous_account_succeeded: bool,
) -> None:
    source_path = tmp_path / "source.png"
    Image.new("RGB", (800, 600)).save(source_path)

    original_content = source_path.read_bytes()

    interruption = interruption_type(
        "Publishing interrupted."
    )

    cleanup_error = PermissionError(
        "Interrupted publication cleanup failed."
    )

    interrupted_paths: list[Path] = []
    cleanup_attempts: list[Path] = []

    class InterruptingPublisher(Publisher):
        def publish(self, post: PreparedPost) -> None:
            assert len(post.images) == 1

            interrupted_path = post.images[0].path

            assert interrupted_path.is_file()

            interrupted_paths.append(interrupted_path)

            raise interruption

    profile = ImageProfile(
        maximum_dimensions=ImageDimensions(
            width=400,
            height=400,
        ),
        output_format="JPEG",
    )

    image_service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.FACEBOOK: profile,
                PublishingDestination.WORDPRESS: profile,
            }
        ),
    )

    facebook_publisher = RecordingPublisher()

    service = PublishPost(
        publisher_router=PublisherRouter(
            {
                PublishingDestination.FACEBOOK: (
                    facebook_publisher
                ),
                PublishingDestination.WORDPRESS: (
                    InterruptingPublisher()
                ),
            }
        ),
        publication_id_generator=(
            create_publication_id_generator()
        ),
        image_preparation_service=image_service,
        image_output_directory=tmp_path / "prepared",
    )

    original_unlink = Path.unlink

    def unlink_with_failure(
        path: Path,
        missing_ok: bool = False,
    ) -> None:
        if path in interrupted_paths:
            cleanup_attempts.append(path)

            if cleanup_fails:
                raise cleanup_error

        original_unlink(
            path,
            missing_ok=missing_ok,
        )

    monkeypatch.setattr(
        Path,
        "unlink",
        unlink_with_failure,
    )

    facebook_account = Account(
        name="Working Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    wordpress_account = Account(
        name="Interrupted WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    accounts = (
        (facebook_account, wordpress_account)
        if previous_account_succeeded
        else (wordpress_account,)
    )

    request = PublishRequest(
        post=Post(
            text="Interrupted publishing test",
            language=Language.ENGLISH,
            images=(
                ImageAttachment(path=source_path),
            ),
        ),
        accounts=accounts,
    )

    progress = []

    with pytest.raises(interruption_type) as error:
        service.execute(
            request,
            on_progress=progress.append,
        )

    assert error.value is interruption

    assert len(interrupted_paths) == 1
    assert cleanup_attempts == interrupted_paths

    prepared_path = interrupted_paths[0]

    assert source_path.read_bytes() == original_content

    if cleanup_fails:
        assert prepared_path.is_file()

        assert (
            "Failed to clean up prepared images"
            in caplog.text
        )

        assert str(cleanup_error) not in caplog.text
        assert (
                f"exception={type(cleanup_error).__name__}"
                in caplog.text
        )
        assert "source=" in caplog.text
        assert "Traceback" not in caplog.text

        assert all(
            record.exc_info is None
            for record in caplog.records
        )

        original_unlink(prepared_path)

    else:
        assert not prepared_path.exists()

    assert not tuple(prepared_path.parent.iterdir())

    if previous_account_succeeded:
        assert len(progress) == 1
        assert progress[0].account is facebook_account
        assert progress[0].succeeded is True
        assert progress[0].cleanup_error is None

        assert len(
            facebook_publisher.published_posts
        ) == 1

        facebook_prepared_path = (
            facebook_publisher
            .published_posts[0]
            .images[0]
            .path
        )

        assert not facebook_prepared_path.exists()

    else:
        assert progress == []
        assert facebook_publisher.published_posts == []
