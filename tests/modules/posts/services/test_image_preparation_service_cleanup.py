"""Image preparation service cleanup tests."""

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

from tests.modules.posts.services.image_preparation_service_helpers import (
    create_test_image,
)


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
