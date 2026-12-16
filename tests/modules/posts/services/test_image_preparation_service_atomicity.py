"""Image preparation service atomicity tests."""

from PIL import Image
from pathlib import Path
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

from tests.modules.posts.services.image_preparation_service_helpers import (
    create_test_image,
)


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
