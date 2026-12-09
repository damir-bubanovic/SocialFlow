from PIL import Image

from pathlib import Path
from typing import NoReturn

import pytest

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


def create_test_image(
    path: Path,
    size: tuple[int, int],
) -> None:
    image = Image.new("RGB", size)
    image.save(path)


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

def test_cleanup_removes_prepared_image_files(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.jpg"
    prepared_path = tmp_path / "prepared.jpg"

    source_path.touch()
    prepared_path.touch()

    attachment = ImageAttachment(path=source_path)

    prepared_image = PreparedImage(
        source=attachment,
        destination=PublishingDestination.INSTAGRAM,
        path=prepared_path,
    )

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={}
        )
    )

    service.cleanup((prepared_image,))

    assert not prepared_path.exists()
    assert source_path.exists()

def test_cleanup_ignores_missing_prepared_image_files(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.jpg"
    missing_path = tmp_path / "missing.jpg"

    source_path.touch()

    attachment = ImageAttachment(path=source_path)

    prepared_image = PreparedImage(
        source=attachment,
        destination=PublishingDestination.INSTAGRAM,
        path=missing_path,
    )

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={}
        )
    )

    service.cleanup((prepared_image,))

    assert source_path.exists()
    assert not missing_path.exists()


def test_prepare_all_cleans_partial_files_when_later_image_fails(
    tmp_path: Path,
) -> None:
    import pytest

    first_source = tmp_path / "first.png"
    second_source = tmp_path / "second.png"

    create_test_image(first_source, (800, 600))
    create_test_image(second_source, (800, 600))

    first_attachment = ImageAttachment(path=first_source)
    second_attachment = ImageAttachment(path=second_source)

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

    class FailingSecondImageService(ImagePreparationService):
        def prepare(
            self,
            attachment: ImageAttachment,
            destination: PublishingDestination,
            output_path: Path,
        ) -> Path:
            if attachment is second_attachment:
                output_path.write_bytes(b"partial image data")
                raise RuntimeError("Second image preparation failed.")

            return super().prepare(
                attachment=attachment,
                destination=destination,
                output_path=output_path,
            )

    service = FailingSecondImageService(
        profile_provider=profile_provider,
    )

    output_directory = tmp_path / "prepared"

    first_output = output_directory / "first-facebook-1.jpg"
    second_output = output_directory / "second-facebook-2.jpg"

    with pytest.raises(
        RuntimeError,
        match="Second image preparation failed.",
    ):
        service.prepare_all(
            attachments=(first_attachment, second_attachment),
            destination=PublishingDestination.FACEBOOK,
            output_directory=output_directory,
        )

    assert not first_output.exists()
    assert not second_output.exists()

    assert first_source.is_file()
    assert second_source.is_file()


def test_prepare_all_does_not_delete_existing_file_on_failure(
    tmp_path: Path,
) -> None:
    from PIL import Image
    import pytest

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

    output_directory = tmp_path / "prepared"
    output_directory.mkdir()

    existing_path = output_directory / "source-facebook-1.jpg"
    original_content = b"Existing file must be preserved"
    existing_path.write_bytes(original_content)

    class FailingPreparationService(ImagePreparationService):
        # noinspection PyShadowingNames
        def prepare(
                self,
                attachment: ImageAttachment,
                destination: PublishingDestination,
                output_path: Path,
        ) -> Path:
            raise RuntimeError("Preparation failed.")

    service = FailingPreparationService(
        profile_provider=profile_provider,
    )

    with pytest.raises(RuntimeError, match="Preparation failed."):
        service.prepare_all(
            attachments=(attachment,),
            destination=PublishingDestination.FACEBOOK,
            output_directory=output_directory,
        )

    assert existing_path.is_file()
    assert existing_path.read_bytes() == original_content
    assert source_path.is_file()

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


def test_cleanup_does_not_remove_another_preparation_result(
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

    first_result = service.prepare_all(
        attachments=(attachment,),
        destination=PublishingDestination.FACEBOOK,
        output_directory=output_directory,
    )

    second_result = service.prepare_all(
        attachments=(attachment,),
        destination=PublishingDestination.FACEBOOK,
        output_directory=output_directory,
    )

    first_path = first_result[0].path
    second_path = second_result[0].path

    assert first_path != second_path
    assert first_path.is_file()
    assert second_path.is_file()

    service.cleanup(first_result)

    assert not first_path.exists()
    assert second_path.is_file()

    with Image.open(second_path) as image:
        assert image.format == "JPEG"
        assert image.size == (800, 600)

    service.cleanup(second_result)

    assert not second_path.exists()
    assert source_path.is_file()


def test_cleanup_continues_when_prepared_image_is_missing(
    tmp_path: Path,
) -> None:
    first_source = tmp_path / "first.png"
    second_source = tmp_path / "second.png"

    create_test_image(first_source, (800, 600))
    create_test_image(second_source, (800, 600))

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

    prepared_images = service.prepare_all(
        attachments=(
            ImageAttachment(path=first_source),
            ImageAttachment(path=second_source),
        ),
        destination=PublishingDestination.FACEBOOK,
        output_directory=tmp_path / "prepared",
    )

    first_path = prepared_images[0].path
    second_path = prepared_images[1].path

    assert first_path.is_file()
    assert second_path.is_file()

    first_path.unlink()

    service.cleanup(prepared_images)

    assert not first_path.exists()
    assert not second_path.exists()

    assert first_source.is_file()
    assert second_source.is_file()


def test_cleanup_reports_file_deletion_failure(
    tmp_path: Path,
    monkeypatch,
) -> None:
    source_path = tmp_path / "source.png"
    create_test_image(source_path, (800, 600))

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

    prepared_images = service.prepare_all(
        attachments=(ImageAttachment(path=source_path),),
        destination=PublishingDestination.FACEBOOK,
        output_directory=tmp_path / "prepared",
    )

    prepared_path = prepared_images[0].path

    original_unlink = Path.unlink

    def failing_unlink(
        path: Path,
        missing_ok: bool = False,
    ) -> None:
        if path == prepared_path:
            raise PermissionError("Permission denied")

        original_unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", failing_unlink)

    import pytest

    with pytest.raises(PermissionError, match="Permission denied"):
        service.cleanup(prepared_images)

    assert prepared_path.is_file()
    assert source_path.is_file()

def test_preserves_processing_error_when_partial_cleanup_fails(
    tmp_path,
    monkeypatch,
    caplog,
):
    from unittest.mock import Mock

    from socialflow.modules.posts.services.image_preparation_service import (
        ImagePreparationService,
    )
    from socialflow.core.destination import (
        PublishingDestination,
    )

    service = ImagePreparationService(profile_provider=Mock())

    source_attachment = Mock()
    source_attachment.path = tmp_path / "source.jpg"

    expected_error = RuntimeError("Image processing failed.")

    def failing_prepare(
            attachment: ImageAttachment,
            destination: PublishingDestination,
            output_path: Path,
    ) -> NoReturn:
        assert attachment.path == tmp_path / "source.jpg"
        assert destination == PublishingDestination.WORDPRESS

        output_path.write_bytes(b"Partial image content")

        raise expected_error

    monkeypatch.setattr(
        service,
        "prepare",
        failing_prepare,
    )

    monkeypatch.setattr(
        service,
        "_output_filename",
        Mock(return_value="prepared.jpg"),
    )

    original_unlink = Path.unlink

    def failing_unlink(path, missing_ok=False):
        if path.name == "prepared.jpg":
            raise OSError("Temporary file deletion failed.")
        return original_unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", failing_unlink)

    with pytest.raises(RuntimeError, match="Image processing failed") as exc:
        service.prepare_all(
            attachments=(source_attachment,),
            destination=PublishingDestination.WORDPRESS,
            output_directory=tmp_path / "prepared",
        )

    assert exc.value is expected_error

    assert "Failed to remove partially prepared image" in caplog.text
    assert "Temporary file deletion failed" not in caplog.text
    assert str(tmp_path) not in caplog.text
    assert "Traceback" not in caplog.text

    assert all(
        record.exc_info is None
        for record in caplog.records
    )

def test_partial_cleanup_continues_after_one_deletion_fails(
    tmp_path: Path,
    monkeypatch,
    caplog,
) -> None:
    from unittest.mock import Mock

    service = ImagePreparationService(
        profile_provider=Mock(),
    )

    first_source = tmp_path / "first.jpg"
    second_source = tmp_path / "second.jpg"

    first_source.touch()
    second_source.touch()

    first_attachment = ImageAttachment(path=first_source)
    second_attachment = ImageAttachment(path=second_source)

    processing_error = RuntimeError("Second image processing failed.")

    def prepare_output(
            attachment: ImageAttachment,
            destination: PublishingDestination,
            output_path: Path,
    ) -> Path:
        assert destination == PublishingDestination.WORDPRESS

        if attachment == second_attachment:
            output_path.write_bytes(b"Partial image content")
            raise processing_error

        output_path.write_bytes(b"Prepared image content")

        return output_path

    prepare_mock = Mock(
        side_effect=prepare_output,
    )

    monkeypatch.setattr(
        service,
        "prepare",
        prepare_mock,
    )

    monkeypatch.setattr(
        service,
        "_output_filename",
        Mock(side_effect=["first.jpg", "second.jpg"]),
    )

    first_output = tmp_path / "prepared" / "first.jpg"
    second_output = tmp_path / "prepared" / "second.jpg"

    original_unlink = Path.unlink
    attempted_deletions: list[Path] = []

    def failing_unlink(
        path: Path,
        missing_ok: bool = False,
    ) -> None:
        attempted_deletions.append(path)

        if path == first_output:
            raise OSError("First temporary image could not be deleted.")

        original_unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", failing_unlink)

    with pytest.raises(
        RuntimeError,
        match="Second image processing failed",
    ) as exc:
        service.prepare_all(
            attachments=(first_attachment, second_attachment),
            destination=PublishingDestination.WORDPRESS,
            output_directory=tmp_path / "prepared",
        )

    assert exc.value is processing_error

    first_staged_path = (
        prepare_mock.call_args_list[0].kwargs["output_path"]
    )

    second_staged_path = (
        prepare_mock.call_args_list[1].kwargs["output_path"]
    )

    assert attempted_deletions == [
        first_staged_path,
        first_output,
        second_staged_path,
    ]

    assert first_staged_path.parent != first_output.parent
    assert second_staged_path.parent != second_output.parent

    assert not first_staged_path.exists()
    assert not second_staged_path.exists()

    assert not first_staged_path.parent.exists()
    assert not second_staged_path.parent.exists()

    assert first_output.is_file()
    assert first_output.read_bytes() == b"Prepared image content"

    assert not second_output.exists()

    assert first_source.is_file()
    assert second_source.is_file()

    assert set(first_output.parent.iterdir()) == {
        first_output,
    }

    assert "Failed to remove partially prepared image" in caplog.text
    assert "First temporary image could not be deleted" not in caplog.text
    assert str(tmp_path) not in caplog.text
    assert "Traceback" not in caplog.text

    assert all(
        record.exc_info is None
        for record in caplog.records
    )

    assert prepare_mock.call_count == 2

@pytest.mark.parametrize(
    "returned_path_type",
    [
        "source",
        "existing",
        "missing",
        "different_output",
    ],
)
def test_prepare_all_rejects_unexpected_returned_output_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    returned_path_type: str,
) -> None:
    source_path = tmp_path / "source.png"
    existing_path = tmp_path / "existing.jpg"
    missing_path = tmp_path / "missing.jpg"

    output_directory = tmp_path / "prepared"
    output_directory.mkdir()

    different_output = output_directory / "unrelated.jpg"

    create_test_image(
        source_path,
        (800, 600),
    )

    existing_path.write_bytes(b"Existing unrelated file")
    different_output.write_bytes(b"Unrelated output file")

    original_source = source_path.read_bytes()
    original_existing = existing_path.read_bytes()
    original_different_output = different_output.read_bytes()

    returned_paths = {
        "source": source_path,
        "existing": existing_path,
        "missing": missing_path,
        "different_output": different_output,
    }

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

    reserved_paths: list[Path] = []

    def unexpected_prepare(
        attachment: ImageAttachment,
        destination: PublishingDestination,
        output_path: Path,
    ) -> Path:
        assert attachment.path == source_path
        assert destination == PublishingDestination.FACEBOOK
        assert not output_path.exists()
        assert output_path.parent.is_dir()

        reserved_paths.append(output_path)

        output_path.write_bytes(b"Partial prepared image")

        return returned_paths[returned_path_type]

    monkeypatch.setattr(
        service,
        "prepare",
        unexpected_prepare,
    )

    with pytest.raises(ValueError):
        service.prepare_all(
            attachments=(
                ImageAttachment(path=source_path),
            ),
            destination=PublishingDestination.FACEBOOK,
            output_directory=output_directory,
        )

    assert len(reserved_paths) == 1
    assert not reserved_paths[0].exists()

    assert source_path.read_bytes() == original_source
    assert existing_path.read_bytes() == original_existing

    assert (
        different_output.read_bytes()
        == original_different_output
    )

    assert not missing_path.exists()

    assert set(output_directory.iterdir()) == {
        different_output,
    }

@pytest.mark.parametrize(
    "path_type",
    [
        "identical",
        "equivalent",
        "symlink",
        "hardlink",
    ],
)
def test_cleanup_rejects_paths_referencing_source_image(
    tmp_path: Path,
    path_type: str,
) -> None:
    source_path = tmp_path / "source.png"

    create_test_image(
        source_path,
        (800, 600),
    )

    original_content = source_path.read_bytes()

    if path_type == "identical":
        prepared_path = source_path

    elif path_type == "equivalent":
        nested_directory = tmp_path / "nested"
        nested_directory.mkdir()

        prepared_path = (
            nested_directory / ".." / source_path.name
        )

    elif path_type == "symlink":
        prepared_path = tmp_path / "prepared-symlink.png"
        prepared_path.symlink_to(source_path)

    else:
        prepared_path = tmp_path / "prepared-hardlink.png"
        prepared_path.hardlink_to(source_path)

    prepared_image = PreparedImage(
        source=ImageAttachment(path=source_path),
        destination=PublishingDestination.FACEBOOK,
        path=prepared_path,
    )

    with pytest.raises(ValueError):
        ImagePreparationService.cleanup(
            (prepared_image,),
        )

    assert source_path.is_file()
    assert source_path.read_bytes() == original_content

    assert prepared_path.exists()
    assert prepared_path.samefile(source_path)

    if path_type == "symlink":
        assert prepared_path.is_symlink()

@pytest.mark.parametrize(
    "path_type",
    [
        "identical",
        "equivalent",
        "symlink",
        "hardlink",
    ],
)
def test_cleanup_protects_other_sources_in_batch(
    tmp_path: Path,
    path_type: str,
) -> None:
    first_source = tmp_path / "first.png"
    second_source = tmp_path / "second.png"
    valid_output = tmp_path / "prepared.jpg"

    create_test_image(first_source, (800, 600))
    create_test_image(second_source, (600, 800))
    create_test_image(valid_output, (400, 400))

    first_content = first_source.read_bytes()
    second_content = second_source.read_bytes()
    output_content = valid_output.read_bytes()

    if path_type == "identical":
        unsafe_output = second_source

    elif path_type == "equivalent":
        nested_directory = tmp_path / "nested"
        nested_directory.mkdir()

        unsafe_output = (
            nested_directory / ".." / second_source.name
        )

    elif path_type == "symlink":
        unsafe_output = tmp_path / "unsafe-symlink.png"
        unsafe_output.symlink_to(second_source)

    else:
        unsafe_output = tmp_path / "unsafe-hardlink.png"
        unsafe_output.hardlink_to(second_source)

    prepared_images = (
        PreparedImage(
            source=ImageAttachment(path=first_source),
            destination=PublishingDestination.FACEBOOK,
            path=unsafe_output,
        ),
        PreparedImage(
            source=ImageAttachment(path=second_source),
            destination=PublishingDestination.FACEBOOK,
            path=valid_output,
        ),
    )

    with pytest.raises(ValueError):
        ImagePreparationService.cleanup(prepared_images)

    assert first_source.read_bytes() == first_content
    assert second_source.read_bytes() == second_content
    assert valid_output.read_bytes() == output_content

    assert unsafe_output.exists()
    assert unsafe_output.samefile(second_source)

    if path_type == "symlink":
        assert unsafe_output.is_symlink()


def test_cleanup_validates_entire_batch_before_deletion(
    tmp_path: Path,
) -> None:
    first_source = tmp_path / "first.png"
    second_source = tmp_path / "second.png"
    valid_output = tmp_path / "prepared.jpg"

    create_test_image(first_source, (800, 600))
    create_test_image(second_source, (600, 800))
    create_test_image(valid_output, (400, 400))

    first_content = first_source.read_bytes()
    second_content = second_source.read_bytes()
    output_content = valid_output.read_bytes()

    prepared_images = (
        PreparedImage(
            source=ImageAttachment(path=first_source),
            destination=PublishingDestination.FACEBOOK,
            path=valid_output,
        ),
        PreparedImage(
            source=ImageAttachment(path=second_source),
            destination=PublishingDestination.FACEBOOK,
            path=second_source,
        ),
    )

    with pytest.raises(ValueError):
        ImagePreparationService.cleanup(prepared_images)

    assert first_source.read_bytes() == first_content
    assert second_source.read_bytes() == second_content
    assert valid_output.read_bytes() == output_content

def test_repeated_cleanup_preserves_later_preparation(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"

    create_test_image(
        source_path,
        (800, 600),
    )

    original_source = source_path.read_bytes()

    attachment = ImageAttachment(
        path=source_path,
    )

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.FACEBOOK: ImageProfile(
                    maximum_dimensions=ImageDimensions(
                        width=800,
                        height=800,
                    ),
                    output_format="JPEG",
                ),
            }
        ),
    )

    output_directory = tmp_path / "prepared"

    first_result = service.prepare_all(
        attachments=(attachment,),
        destination=PublishingDestination.FACEBOOK,
        output_directory=output_directory,
    )

    first_path = first_result[0].path

    assert first_path.is_file()

    service.cleanup(first_result)

    assert not first_path.exists()

    second_result = service.prepare_all(
        attachments=(attachment,),
        destination=PublishingDestination.FACEBOOK,
        output_directory=output_directory,
    )

    second_path = second_result[0].path

    assert second_path.is_file()

    second_content = second_path.read_bytes()

    service.cleanup(first_result)

    assert second_path.is_file()
    assert second_path.read_bytes() == second_content

    assert source_path.read_bytes() == original_source

    service.cleanup(second_result)

    assert not second_path.exists()
    assert source_path.read_bytes() == original_source


def test_repeated_cleanup_preserves_recreated_unrelated_file(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"

    create_test_image(
        source_path,
        (800, 600),
    )

    original_source = source_path.read_bytes()

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.FACEBOOK: ImageProfile(
                    maximum_dimensions=ImageDimensions(
                        width=800,
                        height=800,
                    ),
                    output_format="JPEG",
                ),
            }
        ),
    )

    prepared_images = service.prepare_all(
        attachments=(
            ImageAttachment(path=source_path),
        ),
        destination=PublishingDestination.FACEBOOK,
        output_directory=tmp_path / "prepared",
    )

    prepared_path = prepared_images[0].path

    service.cleanup(prepared_images)

    assert not prepared_path.exists()

    unrelated_content = b"Unrelated replacement file"

    prepared_path.write_bytes(unrelated_content)

    service.cleanup(prepared_images)

    assert prepared_path.is_file()
    assert prepared_path.read_bytes() == unrelated_content

    assert source_path.read_bytes() == original_source

@pytest.mark.parametrize(
    "replacement_type",
    [
        "regular_file",
        "symlink",
        "hardlink",
    ],
)
def test_cleanup_preserves_replaced_prepared_output(
    tmp_path: Path,
    replacement_type: str,
) -> None:
    source_path = tmp_path / "source.png"
    unrelated_path = tmp_path / "unrelated.png"

    create_test_image(source_path, (800, 600))
    create_test_image(unrelated_path, (400, 400))

    source_content = source_path.read_bytes()
    unrelated_content = unrelated_path.read_bytes()

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.FACEBOOK: ImageProfile(
                    maximum_dimensions=ImageDimensions(
                        width=800,
                        height=800,
                    ),
                    output_format="JPEG",
                ),
            }
        ),
    )

    prepared_images = service.prepare_all(
        attachments=(
            ImageAttachment(path=source_path),
        ),
        destination=PublishingDestination.FACEBOOK,
        output_directory=tmp_path / "prepared",
    )

    prepared_path = prepared_images[0].path

    assert prepared_path.is_file()

    displaced_path = tmp_path / "displaced.jpg"
    prepared_path.rename(displaced_path)

    displaced_content = displaced_path.read_bytes()

    if replacement_type == "regular_file":
        prepared_path.write_bytes(
            b"Unrelated replacement content"
        )

    elif replacement_type == "symlink":
        prepared_path.symlink_to(unrelated_path)

    else:
        prepared_path.hardlink_to(unrelated_path)

    replacement_content = prepared_path.read_bytes()

    service.cleanup(prepared_images)

    assert prepared_path.is_file()
    assert prepared_path.read_bytes() == replacement_content

    assert source_path.read_bytes() == source_content
    assert unrelated_path.read_bytes() == unrelated_content
    assert displaced_path.read_bytes() == displaced_content

    if replacement_type == "symlink":
        assert prepared_path.is_symlink()

    elif replacement_type == "hardlink":
        assert prepared_path.samefile(unrelated_path)

def test_cleanup_continues_after_output_deletion_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_path = tmp_path / "source.png"
    first_output = tmp_path / "first.jpg"
    second_output = tmp_path / "second.jpg"
    third_output = tmp_path / "third.jpg"

    create_test_image(source_path, (800, 600))

    source_content = source_path.read_bytes()

    for output_path in (
        first_output,
        second_output,
        third_output,
    ):
        create_test_image(output_path, (400, 400))

    attachment = ImageAttachment(path=source_path)

    prepared_images = tuple(
        PreparedImage(
            source=attachment,
            destination=PublishingDestination.FACEBOOK,
            path=output_path,
        )
        for output_path in (
            first_output,
            second_output,
            third_output,
        )
    )

    deletion_error = PermissionError(
        "Cannot remove first prepared output"
    )

    original_unlink = Path.unlink

    attempted_paths: list[Path] = []

    def failing_unlink(
        path: Path,
        missing_ok: bool = False,
    ) -> None:
        attempted_paths.append(path)

        if path == first_output:
            raise deletion_error

        original_unlink(
            path,
            missing_ok=missing_ok,
        )

    monkeypatch.setattr(
        Path,
        "unlink",
        failing_unlink,
    )

    with pytest.raises(PermissionError) as error:
        ImagePreparationService.cleanup(prepared_images)

    assert error.value is deletion_error

    assert attempted_paths == [
        first_output,
        second_output,
        third_output,
    ]

    assert first_output.is_file()
    assert not second_output.exists()
    assert not third_output.exists()

    assert source_path.read_bytes() == source_content

    monkeypatch.setattr(
        Path,
        "unlink",
        original_unlink,
    )

    ImagePreparationService.cleanup(prepared_images)

    assert not first_output.exists()
    assert source_path.read_bytes() == source_content

@pytest.mark.parametrize(
    "output_state",
    [
        "missing",
        "empty",
    ],
)
def test_prepare_all_rejects_missing_or_empty_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    output_state: str,
) -> None:
    source_path = tmp_path / "source.png"

    create_test_image(source_path, (800, 600))

    source_content = source_path.read_bytes()

    source_attachment = ImageAttachment(path=source_path)

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.FACEBOOK: ImageProfile(
                    maximum_dimensions=ImageDimensions(
                        width=800,
                        height=800,
                    ),
                    output_format="JPEG",
                ),
            }
        ),
    )

    output_directory = tmp_path / "prepared"
    output_directory.mkdir()

    existing_path = output_directory / "existing.jpg"
    existing_content = b"Existing unrelated file"
    existing_path.write_bytes(existing_content)

    reserved_paths: list[Path] = []

    def incomplete_prepare(
        attachment: ImageAttachment,
        destination: PublishingDestination,
        output_path: Path,
    ) -> Path:
        assert attachment.path == source_path
        assert destination == PublishingDestination.FACEBOOK

        reserved_paths.append(output_path)

        assert not output_path.exists()

        if output_state == "empty":
            output_path.touch()

        return output_path

    monkeypatch.setattr(
        service,
        "prepare",
        incomplete_prepare,
    )

    with pytest.raises(ValueError):
        service.prepare_all(
            attachments=(source_attachment,),
            destination=PublishingDestination.FACEBOOK,
            output_directory=output_directory,
        )

    assert len(reserved_paths) == 1
    assert not reserved_paths[0].exists()

    assert source_path.read_bytes() == source_content
    assert existing_path.read_bytes() == existing_content

    assert set(output_directory.iterdir()) == {
        existing_path,
    }

@pytest.mark.parametrize(
    "link_type",
    [
        "symlink",
        "hardlink",
    ],
)
@pytest.mark.parametrize(
    "processing_fails",
    [False, True],
)
def test_prepare_all_rejects_linked_staging_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    link_type: str,
    processing_fails: bool,
) -> None:
    source_path = tmp_path / "source.png"
    unrelated_path = tmp_path / "unrelated.png"

    create_test_image(source_path, (800, 600))
    create_test_image(unrelated_path, (400, 400))

    source_content = source_path.read_bytes()
    unrelated_content = unrelated_path.read_bytes()

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.FACEBOOK: ImageProfile(
                    maximum_dimensions=ImageDimensions(
                        width=800,
                        height=800,
                    ),
                    output_format="JPEG",
                ),
            }
        ),
    )

    output_directory = tmp_path / "prepared"
    staged_paths: list[Path] = []

    processing_error = RuntimeError(
        "Image preparation failed."
    )

    def linked_prepare(
        attachment: ImageAttachment,
        destination: PublishingDestination,
        output_path: Path,
    ) -> Path:
        assert attachment.path == source_path
        assert destination == PublishingDestination.FACEBOOK
        assert not output_path.exists()

        staged_paths.append(output_path)

        if link_type == "symlink":
            output_path.symlink_to(unrelated_path)
        else:
            output_path.hardlink_to(unrelated_path)

        if processing_fails:
            raise processing_error

        return output_path

    monkeypatch.setattr(
        service,
        "prepare",
        linked_prepare,
    )

    with pytest.raises(
        RuntimeError if processing_fails else ValueError
    ) as error:
        service.prepare_all(
            attachments=(
                ImageAttachment(path=source_path),
            ),
            destination=PublishingDestination.FACEBOOK,
            output_directory=output_directory,
        )

    if processing_fails:
        assert error.value is processing_error

    assert len(staged_paths) == 1

    staged_path = staged_paths[0]

    assert staged_path.is_file()
    assert staged_path.samefile(unrelated_path)

    if link_type == "symlink":
        assert staged_path.is_symlink()
    else:
        assert not staged_path.is_symlink()

    assert source_path.read_bytes() == source_content
    assert unrelated_path.read_bytes() == unrelated_content

    assert set(output_directory.iterdir()) == {
        staged_path.parent,
    }

def test_prepare_all_atomically_publishes_prepared_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_path = tmp_path / "source.png"

    create_test_image(source_path, (800, 600))

    source_content = source_path.read_bytes()

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.FACEBOOK: ImageProfile(
                    maximum_dimensions=ImageDimensions(
                        width=400,
                        height=400,
                    ),
                    output_format="JPEG",
                ),
            }
        ),
    )

    output_directory = tmp_path / "prepared"

    publications: list[tuple[Path, Path]] = []

    original_hardlink = Path.hardlink_to

    def track_hardlink(
            path: Path,
            target: Path,
    ) -> None:
        assert path != target
        assert not path.exists()
        assert target.is_file()
        assert target.stat().st_size > 0
        assert path.parent == output_directory
        assert target.parent != output_directory

        with Image.open(target) as staged_image:
            assert staged_image.format == "JPEG"
            assert staged_image.size == (400, 300)
            staged_image.verify()

        original_hardlink(path, target)

        assert path.samefile(target)

        publications.append((path, target))

    monkeypatch.setattr(
        Path,
        "hardlink_to",
        track_hardlink,
    )

    prepared_images = service.prepare_all(
        attachments=(
            ImageAttachment(path=source_path),
        ),
        destination=PublishingDestination.FACEBOOK,
        output_directory=output_directory,
    )

    assert len(prepared_images) == 1

    prepared_path = prepared_images[0].path

    assert len(publications) == 1

    published_path, staged_path = publications[0]

    assert published_path == prepared_path
    assert not staged_path.exists()
    assert not staged_path.parent.exists()

    assert source_path.read_bytes() == source_content

    with Image.open(prepared_path) as processed:
        assert processed.format == "JPEG"
        assert processed.size == (400, 300)
        processed.verify()

    assert set(output_directory.iterdir()) == {
        prepared_path,
    }

    service.cleanup(prepared_images)

    assert not prepared_path.exists()
    assert not list(output_directory.iterdir())
    assert source_path.read_bytes() == source_content

@pytest.mark.parametrize(
    "failure_index",
    [1, 2],
)
def test_prepare_all_cleans_outputs_on_publication_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure_index: int,
) -> None:
    first_source = tmp_path / "first.png"
    second_source = tmp_path / "second.png"

    create_test_image(first_source, (800, 600))
    create_test_image(second_source, (600, 800))

    first_content = first_source.read_bytes()
    second_content = second_source.read_bytes()

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.FACEBOOK: ImageProfile(
                    maximum_dimensions=ImageDimensions(
                        width=400,
                        height=400,
                    ),
                    output_format="JPEG",
                ),
            }
        ),
    )

    output_directory = tmp_path / "prepared"
    output_directory.mkdir()

    existing_path = output_directory / "existing.jpg"
    existing_content = b"Unrelated existing output"
    existing_path.write_bytes(existing_content)

    publication_error = OSError(
        "Exclusive image publication failed."
    )

    original_hardlink = Path.hardlink_to

    attempted_publications: list[Path] = []
    staged_paths: list[Path] = []

    def failing_hardlink(
        path: Path,
        target: Path,
    ) -> None:
        attempted_publications.append(path)
        staged_paths.append(target)

        assert not path.exists()
        assert target.is_file()
        assert target.stat().st_size > 0

        if len(attempted_publications) == failure_index:
            raise publication_error

        original_hardlink(path, target)

    monkeypatch.setattr(
        Path,
        "hardlink_to",
        failing_hardlink,
    )

    with pytest.raises(OSError) as error:
        service.prepare_all(
            attachments=(
                ImageAttachment(path=first_source),
                ImageAttachment(path=second_source),
            ),
            destination=PublishingDestination.FACEBOOK,
            output_directory=output_directory,
        )

    assert error.value is publication_error

    assert len(attempted_publications) == failure_index

    for published_path in attempted_publications:
        assert not published_path.exists()

    for staged_path in staged_paths:
        assert not staged_path.exists()
        assert not staged_path.parent.exists()

    assert first_source.read_bytes() == first_content
    assert second_source.read_bytes() == second_content
    assert existing_path.read_bytes() == existing_content

    assert set(output_directory.iterdir()) == {
        existing_path,
    }

@pytest.mark.parametrize(
    "directory_name",
    [
        "prepared",
        ".socialflow-existing",
    ],
)
def test_prepare_atomically_replaces_existing_output(
    tmp_path: Path,
    directory_name: str,
) -> None:
    output_directory = tmp_path / directory_name
    output_directory.mkdir()

    source_path = tmp_path / "source.png"
    output_path = output_directory / "prepared.jpg"
    original_link = tmp_path / "original.jpg"

    create_test_image(source_path, (800, 600))

    source_content = source_path.read_bytes()
    existing_content = b"Original destination content"

    output_path.write_bytes(existing_content)
    original_link.hardlink_to(output_path)

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.FACEBOOK: ImageProfile(
                    maximum_dimensions=ImageDimensions(
                        width=400,
                        height=400,
                    ),
                    output_format="JPEG",
                ),
            }
        ),
    )

    original_entries = set(tmp_path.iterdir())
    original_output_entries = set(output_directory.iterdir())

    result = service.prepare(
        attachment=ImageAttachment(path=source_path),
        destination=PublishingDestination.FACEBOOK,
        output_path=output_path,
    )

    assert result == output_path

    assert source_path.read_bytes() == source_content
    assert original_link.read_bytes() == existing_content

    assert not output_path.samefile(original_link)

    with Image.open(output_path) as processed:
        assert processed.format == "JPEG"
        assert processed.size == (400, 300)
        processed.verify()

    assert set(tmp_path.iterdir()) == original_entries
    assert set(output_directory.iterdir()) == original_output_entries

@pytest.mark.parametrize(
    "replacement_type",
    [
        "regular_file",
        "symlink",
        "hardlink",
    ],
)
def test_prepare_all_rollback_preserves_replaced_published_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    replacement_type: str,
) -> None:
    first_source = tmp_path / "first.png"
    second_source = tmp_path / "second.png"
    unrelated_path = tmp_path / "unrelated.png"
    displaced_path = tmp_path / "displaced.jpg"

    create_test_image(first_source, (800, 600))
    create_test_image(second_source, (600, 800))
    create_test_image(unrelated_path, (400, 400))

    first_content = first_source.read_bytes()
    second_content = second_source.read_bytes()
    unrelated_content = unrelated_path.read_bytes()

    output_directory = tmp_path / "prepared"
    first_output = output_directory / "first-facebook-1.jpg"

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.FACEBOOK: ImageProfile(
                    maximum_dimensions=ImageDimensions(
                        width=400,
                        height=400,
                    ),
                    output_format="JPEG",
                ),
            }
        ),
    )

    original_prepare = service.prepare

    processing_error = RuntimeError(
        "Second image preparation failed."
    )

    def failing_prepare(
        attachment: ImageAttachment,
        destination: PublishingDestination,
        output_path: Path,
    ) -> Path:
        if attachment.path == second_source:
            assert first_output.is_file()

            first_output.rename(displaced_path)

            if replacement_type == "regular_file":
                first_output.write_bytes(
                    b"Unrelated replacement content"
                )

            elif replacement_type == "symlink":
                first_output.symlink_to(unrelated_path)

            else:
                first_output.hardlink_to(unrelated_path)

            output_path.write_bytes(b"Partial image content")

            raise processing_error

        return original_prepare(
            attachment=attachment,
            destination=destination,
            output_path=output_path,
        )

    monkeypatch.setattr(
        service,
        "prepare",
        failing_prepare,
    )

    with pytest.raises(RuntimeError) as error:
        service.prepare_all(
            attachments=(
                ImageAttachment(path=first_source),
                ImageAttachment(path=second_source),
            ),
            destination=PublishingDestination.FACEBOOK,
            output_directory=output_directory,
        )

    assert error.value is processing_error

    assert first_output.is_file()
    assert displaced_path.is_file()

    if replacement_type == "regular_file":
        assert first_output.read_bytes() == (
            b"Unrelated replacement content"
        )

    elif replacement_type == "symlink":
        assert first_output.is_symlink()
        assert first_output.samefile(unrelated_path)

    else:
        assert not first_output.is_symlink()
        assert first_output.samefile(unrelated_path)

    with Image.open(displaced_path) as processed:
        assert processed.format == "JPEG"
        assert processed.size == (400, 300)
        processed.verify()

    assert first_source.read_bytes() == first_content
    assert second_source.read_bytes() == second_content
    assert unrelated_path.read_bytes() == unrelated_content

    assert set(output_directory.iterdir()) == {
        first_output,
    }

@pytest.mark.parametrize(
    "failure_operation",
    ["unlink", "rmdir"],
)
def test_prepare_all_rolls_back_on_staging_cleanup_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure_operation: str,
) -> None:
    source_path = tmp_path / "source.png"
    output_directory = tmp_path / "prepared"

    create_test_image(source_path, (800, 600))
    original_content = source_path.read_bytes()

    output_directory.mkdir()

    existing_path = output_directory / "existing.jpg"
    existing_content = b"Existing unrelated image"
    existing_path.write_bytes(existing_content)

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.FACEBOOK: ImageProfile(
                    maximum_dimensions=ImageDimensions(
                        width=400,
                        height=400,
                    ),
                    output_format="JPEG",
                ),
            }
        ),
    )

    cleanup_error = PermissionError(
        "Private staging cleanup failed."
    )

    failure_paths: list[Path] = []

    original_unlink = Path.unlink
    original_rmdir = Path.rmdir

    def unlink_with_failure(
        path: Path,
        missing_ok: bool = False,
    ) -> None:
        if (
            failure_operation == "unlink"
            and path.parent.parent == output_directory
            and path.parent.name.startswith(".socialflow-")
            and not failure_paths
        ):
            failure_paths.append(path)
            raise cleanup_error

        original_unlink(
            path,
            missing_ok=missing_ok,
        )

    def rmdir_with_failure(path: Path) -> None:
        if (
            failure_operation == "rmdir"
            and path.parent == output_directory
            and path.name.startswith(".socialflow-")
            and not failure_paths
        ):
            failure_paths.append(path)
            raise cleanup_error

        original_rmdir(path)

    monkeypatch.setattr(
        Path,
        "unlink",
        unlink_with_failure,
    )

    monkeypatch.setattr(
        Path,
        "rmdir",
        rmdir_with_failure,
    )

    with pytest.raises(PermissionError) as error:
        service.prepare_all(
            attachments=(
                ImageAttachment(path=source_path),
            ),
            destination=PublishingDestination.FACEBOOK,
            output_directory=output_directory,
        )

    assert error.value is cleanup_error
    assert len(failure_paths) == 1

    assert not failure_paths[0].exists()

    assert source_path.read_bytes() == original_content
    assert existing_path.read_bytes() == existing_content

    assert set(output_directory.iterdir()) == {
        existing_path,
    }

@pytest.mark.parametrize(
    "failure_operation",
    ["unlink", "rmdir"],
)
def test_prepare_all_preserves_persistent_staging_cleanup_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    failure_operation: str,
) -> None:
    source_path = tmp_path / "source.png"
    output_directory = tmp_path / "prepared"

    create_test_image(source_path, (800, 600))
    original_content = source_path.read_bytes()

    output_directory.mkdir()

    existing_path = output_directory / "existing.jpg"
    existing_content = b"Existing unrelated image"
    existing_path.write_bytes(existing_content)

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.FACEBOOK: ImageProfile(
                    maximum_dimensions=ImageDimensions(
                        width=400,
                        height=400,
                    ),
                    output_format="JPEG",
                ),
            }
        ),
    )

    cleanup_error = PermissionError(
        "Persistent private staging cleanup failure."
    )

    failure_paths: list[Path] = []

    original_unlink = Path.unlink
    original_rmdir = Path.rmdir

    def unlink_with_failure(
        path: Path,
        missing_ok: bool = False,
    ) -> None:
        if (
            failure_operation == "unlink"
            and path.parent.parent == output_directory
            and path.parent.name.startswith(".socialflow-")
        ):
            failure_paths.append(path)
            raise cleanup_error

        original_unlink(
            path,
            missing_ok=missing_ok,
        )

    def rmdir_with_failure(path: Path) -> None:
        if (
            failure_operation == "rmdir"
            and path.parent == output_directory
            and path.name.startswith(".socialflow-")
        ):
            failure_paths.append(path)
            raise cleanup_error

        original_rmdir(path)

    monkeypatch.setattr(
        Path,
        "unlink",
        unlink_with_failure,
    )

    monkeypatch.setattr(
        Path,
        "rmdir",
        rmdir_with_failure,
    )

    with pytest.raises(PermissionError) as error:
        service.prepare_all(
            attachments=(
                ImageAttachment(path=source_path),
            ),
            destination=PublishingDestination.FACEBOOK,
            output_directory=output_directory,
        )

    assert error.value is cleanup_error

    assert len(failure_paths) == 2
    assert failure_paths[0] == failure_paths[1]

    assert source_path.read_bytes() == original_content
    assert existing_path.read_bytes() == existing_content

    assert not (
        output_directory / "source-facebook-1.jpg"
    ).exists()

    staging_directory = (
        failure_paths[0].parent
        if failure_operation == "unlink"
        else failure_paths[0]
    )

    assert staging_directory.is_dir()

    assert set(output_directory.iterdir()) == {
        existing_path,
        staging_directory,
    }

    if failure_operation == "unlink":
        assert set(staging_directory.iterdir()) == {
            failure_paths[0],
        }

        with Image.open(failure_paths[0]) as image:
            assert image.format == "JPEG"
            assert image.size == (400, 300)
            image.verify()

        assert (
            "Failed to remove partially prepared image"
            in caplog.text
        )

        original_unlink(failure_paths[0])

    else:
        assert not tuple(staging_directory.iterdir())

    assert (
        "Failed to remove image staging directory"
        in caplog.text
    )

    assert str(cleanup_error) not in caplog.text
    assert type(cleanup_error).__name__ in caplog.text
    assert str(tmp_path) not in caplog.text
    assert "Traceback" not in caplog.text

    assert all(
        record.exc_info is None
        for record in caplog.records
    )

    original_rmdir(staging_directory)

    assert set(output_directory.iterdir()) == {
        existing_path,
    }

@pytest.mark.parametrize(
    "path_type",
    [
        "identical",
        "equivalent",
        "symlink",
        "hardlink",
    ],
)
def test_prepared_image_remove_output_protects_source(
    tmp_path: Path,
    path_type: str,
) -> None:
    source_path = tmp_path / "source.png"

    create_test_image(source_path, (800, 600))
    original_content = source_path.read_bytes()

    if path_type == "identical":
        output_path = source_path

    elif path_type == "equivalent":
        nested_directory = tmp_path / "nested"
        nested_directory.mkdir()

        output_path = (
            nested_directory / ".." / source_path.name
        )

    elif path_type == "symlink":
        output_path = tmp_path / "prepared.png"
        output_path.symlink_to(source_path)

    else:
        output_path = tmp_path / "prepared.png"
        output_path.hardlink_to(source_path)

    prepared_image = PreparedImage(
        source=ImageAttachment(path=source_path),
        destination=PublishingDestination.FACEBOOK,
        path=output_path,
    )

    with pytest.raises(
        ValueError,
        match="source image",
    ):
        prepared_image.remove_output()

    assert source_path.is_file()
    assert source_path.read_bytes() == original_content
    assert output_path.exists()
    assert output_path.samefile(source_path)

    if path_type == "symlink":
        assert output_path.is_symlink()

@pytest.mark.parametrize("existing_directory", [False, True])
@pytest.mark.parametrize("output_mode", [0o600, 0o644, 0o755])
def test_prepare_all_enforces_private_permissions(
    tmp_path,
    existing_directory,
    output_mode,
) -> None:
    import os
    import stat

    if os.name != "posix":
        pytest.skip("POSIX filesystem protection required")

    source_path = tmp_path / "source.png"
    create_test_image(source_path, (800, 600))
    source_path.chmod(0o644)

    source_content = source_path.read_bytes()
    output_directory = tmp_path / "prepared"

    if existing_directory:
        output_directory.mkdir()
        output_directory.chmod(0o755)

    class PermissionPreparationService(ImagePreparationService):
        def prepare(
                self,
                attachment: ImageAttachment,
                destination: PublishingDestination,
                output_path: Path,
        ) -> Path:
            result = super().prepare(
                attachment=attachment,
                destination=destination,
                output_path=output_path,
            )

            result.chmod(output_mode)

            return result

    service = PermissionPreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.FACEBOOK: ImageProfile(
                    maximum_dimensions=ImageDimensions(
                        width=800,
                        height=800,
                    ),
                    output_format="JPEG",
                ),
            },
        ),
    )

    previous_umask = os.umask(0o022)

    try:
        prepared_images = service.prepare_all(
            attachments=(ImageAttachment(path=source_path),),
            destination=PublishingDestination.FACEBOOK,
            output_directory=output_directory,
        )
    finally:
        os.umask(previous_umask)

    assert len(prepared_images) == 1

    prepared_path = prepared_images[0].path

    assert stat.S_IMODE(
        output_directory.stat().st_mode
    ) == 0o700

    assert stat.S_IMODE(
        prepared_path.stat().st_mode
    ) == 0o600

    assert stat.S_IMODE(
        source_path.stat().st_mode
    ) == 0o644

    assert source_path.read_bytes() == source_content
    assert not prepared_path.samefile(source_path)
    assert prepared_path.stat().st_nlink == 1

    with Image.open(prepared_path) as image:
        assert image.format == "JPEG"
        assert image.size == (800, 600)

    assert set(output_directory.iterdir()) == {
        prepared_path,
    }

    service.cleanup(prepared_images)

    assert not prepared_path.exists()
    assert not tuple(output_directory.iterdir())
    assert source_path.read_bytes() == source_content


@pytest.mark.parametrize("dangling", [False, True])
def test_prepare_all_rejects_symlink_output_directory(
    tmp_path,
    dangling,
) -> None:
    import os
    import stat

    if os.name != "posix":
        pytest.skip("POSIX filesystem protection required")

    source_path = tmp_path / "source.png"
    create_test_image(source_path, (800, 600))
    source_path.chmod(0o644)

    source_content = source_path.read_bytes()

    external_directory = tmp_path / "external"

    if not dangling:
        external_directory.mkdir()
        external_directory.chmod(0o755)

    output_directory = tmp_path / "prepared"
    output_directory.symlink_to(
        external_directory,
        target_is_directory=True,
    )

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.FACEBOOK: ImageProfile(
                    maximum_dimensions=ImageDimensions(
                        width=800,
                        height=800,
                    ),
                    output_format="JPEG",
                ),
            },
        ),
    )

    with pytest.raises(OSError):
        service.prepare_all(
            attachments=(ImageAttachment(path=source_path),),
            destination=PublishingDestination.FACEBOOK,
            output_directory=output_directory,
        )

    assert output_directory.is_symlink()
    assert source_path.read_bytes() == source_content

    assert stat.S_IMODE(
        source_path.stat().st_mode
    ) == 0o644

    if dangling:
        assert not external_directory.exists()
    else:
        assert not tuple(external_directory.iterdir())

        assert stat.S_IMODE(
            external_directory.stat().st_mode
        ) == 0o755

@pytest.mark.parametrize("failure_index", [1, 2])
@pytest.mark.parametrize(
    "error_type",
    [PermissionError, OSError, KeyboardInterrupt, SystemExit],
)
def test_prepare_all_rolls_back_after_permission_failure(
    monkeypatch,
    tmp_path,
    failure_index,
    error_type,
) -> None:
    from socialflow.infrastructure.storage.private_storage import (
        secure_existing_file,
    )

    first_path = tmp_path / "first.png"
    second_path = tmp_path / "second.png"

    create_test_image(first_path, (800, 600))
    create_test_image(second_path, (600, 800))

    source_contents = {
        first_path: first_path.read_bytes(),
        second_path: second_path.read_bytes(),
    }

    output_directory = tmp_path / "prepared"
    output_directory.mkdir()

    unrelated_path = output_directory / "unrelated.jpg"
    unrelated_path.write_bytes(b"unrelated image")

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.FACEBOOK: ImageProfile(
                    maximum_dimensions=ImageDimensions(
                        width=800,
                        height=800,
                    ),
                    output_format="JPEG",
                ),
            },
        ),
    )

    permission_attempts: list[Path] = []
    failure = error_type("Permission enforcement failed")

    def controlled_permission_enforcement(path: Path) -> None:
        permission_attempts.append(path)

        assert path.is_file()
        assert path.parent.parent == output_directory

        if len(permission_attempts) == failure_index:
            raise failure

        secure_existing_file(path)

    monkeypatch.setattr(
        "socialflow.modules.posts.services."
        "image_preparation_service.secure_existing_file",
        controlled_permission_enforcement,
    )

    with pytest.raises(error_type) as error:
        service.prepare_all(
            attachments=(
                ImageAttachment(path=first_path),
                ImageAttachment(path=second_path),
            ),
            destination=PublishingDestination.FACEBOOK,
            output_directory=output_directory,
        )

    assert error.value is failure
    assert len(permission_attempts) == failure_index

    for staged_path in permission_attempts:
        assert not staged_path.exists()
        assert not staged_path.parent.exists()

    for source_path, content in source_contents.items():
        assert source_path.read_bytes() == content

    assert unrelated_path.read_bytes() == b"unrelated image"

    assert set(output_directory.iterdir()) == {
        unrelated_path,
    }

@pytest.mark.parametrize(
    "directory_type",
    ["regular_file", "fifo", "symlink", "dangling_symlink"],
)
def test_prepare_all_rejects_unsafe_output_directory(
    monkeypatch,
    tmp_path,
    directory_type,
) -> None:
    import os
    import stat

    if os.name != "posix":
        pytest.skip("POSIX filesystem protection required")

    source_path = tmp_path / "source.png"
    create_test_image(source_path, (800, 600))
    source_path.chmod(0o644)

    source_content = source_path.read_bytes()

    output_directory = tmp_path / "prepared"
    external_directory = tmp_path / "external"

    if directory_type == "regular_file":
        output_directory.write_bytes(b"unrelated file")
        output_directory.chmod(0o644)
    elif directory_type == "fifo":
        os.mkfifo(output_directory, 0o600)
    else:
        if directory_type == "symlink":
            external_directory.mkdir()
            external_directory.chmod(0o755)

        output_directory.symlink_to(
            external_directory,
            target_is_directory=True,
        )

    original_stat = output_directory.lstat()

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.FACEBOOK: ImageProfile(
                    maximum_dimensions=ImageDimensions(
                        width=800,
                        height=800,
                    ),
                    output_format="JPEG",
                ),
            },
        ),
    )

    preparation_attempts = []

    def unexpected_prepare(**kwargs):
        preparation_attempts.append(kwargs)
        pytest.fail("Unsafe output directory reached image processing")

    monkeypatch.setattr(
        service,
        "prepare",
        unexpected_prepare,
    )

    with pytest.raises(OSError):
        service.prepare_all(
            attachments=(ImageAttachment(path=source_path),),
            destination=PublishingDestination.FACEBOOK,
            output_directory=output_directory,
        )

    assert not preparation_attempts

    current_stat = output_directory.lstat()

    assert current_stat.st_dev == original_stat.st_dev
    assert current_stat.st_ino == original_stat.st_ino
    assert current_stat.st_mode == original_stat.st_mode

    assert source_path.read_bytes() == source_content
    assert stat.S_IMODE(source_path.stat().st_mode) == 0o644

    if directory_type == "regular_file":
        assert output_directory.read_bytes() == b"unrelated file"
    elif directory_type == "fifo":
        assert stat.S_ISFIFO(current_stat.st_mode)
    elif directory_type == "symlink":
        assert output_directory.is_symlink()
        assert not tuple(external_directory.iterdir())
        assert stat.S_IMODE(
            external_directory.stat().st_mode
        ) == 0o755
    else:
        assert output_directory.is_symlink()
        assert not external_directory.exists()

@pytest.mark.parametrize("directory_mode", [0o700, 0o750, 0o755])
def test_direct_prepare_preserves_directory_permissions(
    tmp_path,
    directory_mode,
) -> None:
    import os
    import stat

    if os.name != "posix":
        pytest.skip("POSIX filesystem protection required")

    source_path = tmp_path / "source.png"
    create_test_image(source_path, (800, 600))
    source_path.chmod(0o644)

    source_content = source_path.read_bytes()

    output_directory = tmp_path / "caller_owned"
    output_directory.mkdir()
    output_directory.chmod(directory_mode)

    unrelated_path = output_directory / "unrelated.txt"
    unrelated_path.write_bytes(b"unrelated content")
    unrelated_path.chmod(0o644)

    output_path = output_directory / "prepared.jpg"

    service = ImagePreparationService(
        profile_provider=ImageProfileProvider(
            profiles={
                PublishingDestination.FACEBOOK: ImageProfile(
                    maximum_dimensions=ImageDimensions(
                        width=800,
                        height=800,
                    ),
                    output_format="JPEG",
                ),
            },
        ),
    )

    result = service.prepare(
        attachment=ImageAttachment(path=source_path),
        destination=PublishingDestination.FACEBOOK,
        output_path=output_path,
    )

    assert result == output_path
    assert output_path.is_file()
    assert not output_path.samefile(source_path)

    assert stat.S_IMODE(
        output_directory.stat().st_mode
    ) == directory_mode

    assert stat.S_IMODE(
        source_path.stat().st_mode
    ) == 0o644

    assert stat.S_IMODE(
        unrelated_path.stat().st_mode
    ) == 0o644

    assert source_path.read_bytes() == source_content
    assert unrelated_path.read_bytes() == b"unrelated content"

    with Image.open(output_path) as image:
        assert image.format == "JPEG"
        assert image.size == (800, 600)

    assert set(output_directory.iterdir()) == {
        unrelated_path,
        output_path,
    }