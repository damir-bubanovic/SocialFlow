"""Image preparation service storage security tests."""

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
