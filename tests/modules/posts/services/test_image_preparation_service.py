"""Image preparation service basic tests."""

from PIL import Image
from pathlib import Path
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.services.image_preparation_service import (
    ImagePreparationService,
)
from socialflow.modules.posts.services.image_processor import ImageDimensions
from socialflow.modules.posts.services.image_profile import ImageProfile
from socialflow.modules.posts.services.image_profile_provider import (
    ImageProfileProvider,
)
from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.modules.posts.services.prepared_image import PreparedImage

from tests.modules.posts.services.image_preparation_service_helpers import (
    create_test_image,
)


def test_image_preparation_service_uses_destination_profile(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "prepared.jpg"

    create_test_image(
        source_path,
        (600, 1000),
    )

    profile = ImageProfile(
        maximum_dimensions=ImageDimensions(
            width=400,
            height=500,
        ),
        output_format="JPEG",
        minimum_aspect_ratio=0.8,
        maximum_aspect_ratio=1.91,
    )

    provider = ImageProfileProvider(
        profiles={
            PublishingDestination.INSTAGRAM: profile,
        }
    )

    service = ImagePreparationService(
        profile_provider=provider,
    )

    attachment = ImageAttachment(
        path=source_path,
    )

    result = service.prepare(
        attachment=attachment,
        destination=PublishingDestination.INSTAGRAM,
        output_path=output_path,
    )

    assert result == output_path
    assert output_path.is_file()

    with Image.open(output_path) as prepared:
        assert prepared.size == (400, 500)
        assert prepared.format == "JPEG"


def test_image_preparation_service_preserves_original(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "prepared.jpg"

    create_test_image(
        source_path,
        (1600, 900),
    )

    profile = ImageProfile(
        maximum_dimensions=ImageDimensions(
            width=800,
            height=800,
        ),
        output_format="JPEG",
    )

    provider = ImageProfileProvider(
        profiles={
            PublishingDestination.INSTAGRAM: profile,
        }
    )

    service = ImagePreparationService(
        profile_provider=provider,
    )

    attachment = ImageAttachment(
        path=source_path,
    )

    service.prepare(
        attachment=attachment,
        destination=PublishingDestination.INSTAGRAM,
        output_path=output_path,
    )

    with Image.open(source_path) as original:
        assert original.size == (1600, 900)
        assert original.format == "PNG"


def test_image_preparation_service_rejects_unconfigured_destination(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "prepared.jpg"

    create_test_image(
        source_path,
        (1000, 1000),
    )

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(),
    )

    attachment = ImageAttachment(
        path=source_path,
    )

    try:
        service.prepare(
            attachment=attachment,
            destination=PublishingDestination.WORDPRESS,
            output_path=output_path,
        )
    except ValueError as error:
        assert str(error) == "No image profile configured for: wordpress"
    else:
        raise AssertionError("Expected ValueError")


def test_image_preparation_service_prepares_multiple_images(
    tmp_path: Path,
) -> None:
    first_path = tmp_path / "first.png"
    second_path = tmp_path / "second.png"
    output_directory = tmp_path / "prepared"

    create_test_image(
        first_path,
        (1600, 900),
    )
    create_test_image(
        second_path,
        (1200, 1200),
    )

    profile = ImageProfile(
        maximum_dimensions=ImageDimensions(
            width=800,
            height=800,
        ),
        output_format="JPEG",
    )

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.INSTAGRAM: profile,
            }
        ),
    )

    result = service.prepare_all(
        attachments=(
            ImageAttachment(path=first_path),
            ImageAttachment(path=second_path),
        ),
        destination=PublishingDestination.INSTAGRAM,
        output_directory=output_directory,
    )

    assert len(result) == 2

    assert result[0].source.path == first_path
    assert result[0].destination == PublishingDestination.INSTAGRAM
    assert result[0].path == (
            output_directory / "first-instagram-1.jpg"
    )

    assert result[1].source.path == second_path
    assert result[1].destination == PublishingDestination.INSTAGRAM
    assert result[1].path == (
            output_directory / "second-instagram-2.jpg"
    )

    assert all(
        prepared.path.is_file()
        for prepared in result
    )


def test_prepare_all_applies_profile_to_each_image(
    tmp_path: Path,
) -> None:
    first_path = tmp_path / "first.png"
    second_path = tmp_path / "second.png"
    output_directory = tmp_path / "prepared"

    create_test_image(
        first_path,
        (1600, 800),
    )
    create_test_image(
        second_path,
        (800, 1600),
    )

    profile = ImageProfile(
        maximum_dimensions=ImageDimensions(
            width=800,
            height=800,
        ),
        output_format="JPEG",
    )

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.INSTAGRAM: profile,
            }
        ),
    )

    result = service.prepare_all(
        attachments=(
            ImageAttachment(path=first_path),
            ImageAttachment(path=second_path),
        ),
        destination=PublishingDestination.INSTAGRAM,
        output_directory=output_directory,
    )

    with Image.open(result[0].path) as first:
        assert first.size == (800, 400)
        assert first.format == "JPEG"

    with Image.open(result[1].path) as second:
        assert second.size == (400, 800)
        assert second.format == "JPEG"


def test_prepare_all_accepts_no_images(
    tmp_path: Path,
) -> None:
    output_directory = tmp_path / "prepared"

    profile = ImageProfile(
        maximum_dimensions=ImageDimensions(
            width=800,
            height=800,
        ),
        output_format="JPEG",
    )

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.INSTAGRAM: profile,
            }
        ),
    )

    result = service.prepare_all(
        attachments=(),
        destination=PublishingDestination.INSTAGRAM,
        output_directory=output_directory,
    )

    assert result == ()


def test_prepare_all_uses_unique_filename_when_output_exists(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"
    Image.new("RGB", (800, 600)).save(source_path)

    attachment = ImageAttachment(path=source_path)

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

    service = ImagePreparationService(
        profile_provider=profile_provider,
    )

    output_directory = tmp_path / "prepared"
    output_directory.mkdir()

    existing_path = output_directory / "source-facebook-1.jpg"
    existing_content = b"Existing image must not be overwritten"
    existing_path.write_bytes(existing_content)

    prepared_images = service.prepare_all(
        attachments=(attachment,),
        destination=PublishingDestination.FACEBOOK,
        output_directory=output_directory,
    )

    assert len(prepared_images) == 1

    prepared_path = prepared_images[0].path

    assert prepared_path != existing_path
    assert prepared_path.is_file()
    assert prepared_path.suffix == ".jpg"

    assert existing_path.read_bytes() == existing_content

    with Image.open(prepared_path) as prepared_image:
        assert prepared_image.format == "JPEG"
        assert prepared_image.size == (800, 600)

    service.cleanup(prepared_images)

    assert not prepared_path.exists()
    assert existing_path.read_bytes() == existing_content
    assert source_path.is_file()


def test_prepare_all_preserves_reserved_output_filename(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"
    create_test_image(source_path, (800, 600))

    attachment = ImageAttachment(path=source_path)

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

    service = ImagePreparationService(
        profile_provider=profile_provider,
    )

    output_directory = tmp_path / "prepared"
    output_directory.mkdir()

    reserved_path = output_directory / "source-facebook-1.jpg"

    with reserved_path.open("xb") as reserved_file:
        reserved_file.write(b"Reserved by another operation")

    prepared_images = service.prepare_all(
        attachments=(attachment,),
        destination=PublishingDestination.FACEBOOK,
        output_directory=output_directory,
    )

    assert len(prepared_images) == 1

    prepared_path = prepared_images[0].path

    assert prepared_path != reserved_path
    assert prepared_path.is_file()
    assert reserved_path.read_bytes() == b"Reserved by another operation"

    with Image.open(prepared_path) as image:
        assert image.format == "JPEG"
        assert image.size == (800, 600)

    service.cleanup(prepared_images)

    assert not prepared_path.exists()
    assert reserved_path.read_bytes() == b"Reserved by another operation"
    assert source_path.is_file()


def test_concurrent_preparation_uses_distinct_output_files(
    tmp_path: Path,
) -> None:
    from concurrent.futures import ThreadPoolExecutor

    source_path = tmp_path / "source.png"
    create_test_image(source_path, (800, 600))

    attachment = ImageAttachment(path=source_path)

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

    service = ImagePreparationService(
        profile_provider=profile_provider,
    )

    output_directory = tmp_path / "prepared"

    def prepare_once() -> tuple[PreparedImage, ...]:
        return service.prepare_all(
            attachments=(attachment,),
            destination=PublishingDestination.FACEBOOK,
            output_directory=output_directory,
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(prepare_once)
            for _ in range(2)
        ]

        first_result = futures[0].result()
        second_result = futures[1].result()

    first_path = first_result[0].path
    second_path = second_result[0].path

    assert first_path != second_path
    assert first_path.is_file()
    assert second_path.is_file()

    with Image.open(first_path) as first_image:
        assert first_image.format == "JPEG"

    with Image.open(second_path) as second_image:
        assert second_image.format == "JPEG"

    service.cleanup(first_result)
    service.cleanup(second_result)

    assert not first_path.exists()
    assert not second_path.exists()
    assert source_path.is_file()
