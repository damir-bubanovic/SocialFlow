"""Image processor atomicity tests."""

from pathlib import Path
from typing import NoReturn
import pytest
from PIL import Image
from socialflow.modules.posts.services.image_processor import (
    ImageDimensions,
    ImageProcessor,
)
from socialflow.modules.posts.models.image_attachment import ImageAttachment

from tests.modules.posts.services.image_test_helpers import create_test_image


@pytest.mark.parametrize(
    "collision_type",
    [
        "identical",
        "equivalent",
        "symlink",
        "hardlink",
    ],
)
def test_process_rejects_source_output_collision(
    tmp_path: Path,
    collision_type: str,
) -> None:
    source_path = tmp_path / "source.png"

    create_test_image(
        source_path,
        (200, 100),
    )

    original_content = source_path.read_bytes()

    if collision_type == "identical":
        output_path = source_path

    elif collision_type == "equivalent":
        nested_path = tmp_path / "nested"
        nested_path.mkdir()

        output_path = (
            nested_path / ".." / source_path.name
        )

    elif collision_type == "symlink":
        output_path = tmp_path / "alias.png"
        output_path.symlink_to(source_path)

    else:
        output_path = tmp_path / "alias.png"
        output_path.hardlink_to(source_path)

    assert output_path.samefile(source_path)

    with pytest.raises(ValueError):
        ImageProcessor.process(
            attachment=ImageAttachment(
                path=source_path,
            ),
            maximum=ImageDimensions(
                width=100,
                height=100,
            ),
            output_path=output_path,
            output_format="PNG",
        )

    assert source_path.is_file()
    assert source_path.read_bytes() == original_content
    assert output_path.samefile(source_path)

    if collision_type == "symlink":
        assert output_path.is_symlink()

    with Image.open(source_path) as source:
        assert source.size == (200, 100)
        assert source.format == "PNG"


def test_process_accepts_distinct_source_and_output_paths(
    tmp_path: Path,
) -> None:
    source_directory = tmp_path / "source"
    output_directory = tmp_path / "output"

    source_directory.mkdir()
    output_directory.mkdir()

    source_path = source_directory / "image.png"
    output_path = output_directory / "image.png"

    create_test_image(
        source_path,
        (200, 100),
    )

    original_content = source_path.read_bytes()

    result = ImageProcessor.process(
        attachment=ImageAttachment(
            path=source_path,
        ),
        maximum=ImageDimensions(
            width=100,
            height=100,
        ),
        output_path=output_path,
        output_format="PNG",
    )

    assert result == output_path
    assert output_path.is_file()
    assert not output_path.samefile(source_path)
    assert source_path.read_bytes() == original_content

    with Image.open(source_path) as source:
        assert source.size == (200, 100)

    with Image.open(output_path) as processed:
        assert processed.size == (100, 50)
        assert processed.mode == "RGB"
        assert processed.format == "PNG"


@pytest.mark.parametrize(
    "output_exists",
    [False, True],
)
def test_process_preserves_output_state_on_save_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    output_exists: bool,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "prepared.jpg"

    with Image.new("RGB", (800, 600)) as source:
        source.save(source_path)

    source_content = source_path.read_bytes()
    existing_content = b"Existing output must be preserved"

    if output_exists:
        output_path.write_bytes(existing_content)

    original_entries = set(tmp_path.iterdir())

    save_error = OSError("Image encoding failed.")

    def failing_save(
        self: Image.Image,
        fp,
        **params,
    ) -> None:
        assert self.mode == "RGB"
        assert params.pop("format") == "JPEG"
        assert not params

        if hasattr(fp, "write"):
            fp.write(b"Partial encoded image")
        else:
            Path(fp).write_bytes(b"Partial encoded image")

        raise save_error

    monkeypatch.setattr(
        Image.Image,
        "save",
        failing_save,
    )

    with pytest.raises(OSError) as error:
        ImageProcessor.process(
            attachment=ImageAttachment(path=source_path),
            maximum=ImageDimensions(
                width=400,
                height=400,
            ),
            output_path=output_path,
            output_format="JPEG",
        )

    assert error.value is save_error
    assert source_path.read_bytes() == source_content

    if output_exists:
        assert output_path.read_bytes() == existing_content
    else:
        assert not output_path.exists()

    assert set(tmp_path.iterdir()) == original_entries


@pytest.mark.parametrize(
    "output_exists",
    [False, True],
)
def test_process_preserves_output_state_on_staged_flush_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    output_exists: bool,
) -> None:
    from importlib import import_module

    processor_module = import_module(
        "socialflow.modules.posts.services.image_processor"
    )

    source_path = tmp_path / "source.png"
    output_path = tmp_path / "prepared.jpg"

    with Image.new("RGB", (800, 600)) as source:
        source.save(source_path)

    source_content = source_path.read_bytes()
    existing_content = b"Existing output must be preserved"

    if output_exists:
        output_path.write_bytes(existing_content)

    original_entries = set(tmp_path.iterdir())

    flush_error = OSError("Staged output flush failed.")

    original_temporary_file = processor_module.NamedTemporaryFile

    def failing_temporary_file(*args, **kwargs):
        temporary_file = original_temporary_file(
            *args,
            **kwargs,
        )

        def failing_flush() -> NoReturn:
            raise flush_error

        temporary_file.flush = failing_flush

        return temporary_file

    monkeypatch.setattr(
        processor_module,
        "NamedTemporaryFile",
        failing_temporary_file,
    )

    with pytest.raises(OSError) as error:
        ImageProcessor.process(
            attachment=ImageAttachment(path=source_path),
            maximum=ImageDimensions(
                width=400,
                height=400,
            ),
            output_path=output_path,
            output_format="JPEG",
        )

    assert error.value is flush_error
    assert source_path.read_bytes() == source_content

    if output_exists:
        assert output_path.read_bytes() == existing_content
    else:
        assert not output_path.exists()

    assert set(tmp_path.iterdir()) == original_entries


@pytest.mark.parametrize(
    "output_exists",
    [False, True],
)
def test_process_preserves_output_on_atomic_replace_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    output_exists: bool,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "prepared.jpg"

    with Image.new("RGB", (800, 600)) as source:
        source.save(source_path)

    source_content = source_path.read_bytes()
    existing_content = b"Existing output must be preserved"

    if output_exists:
        output_path.write_bytes(existing_content)

    original_entries = set(tmp_path.iterdir())

    replace_error = OSError("Atomic output replacement failed.")

    def failing_replace(
        path: Path,
        target: Path,
    ) -> NoReturn:
        assert path != output_path
        assert target == output_path
        assert path.is_file()
        assert path.stat().st_size > 0

        raise replace_error

    monkeypatch.setattr(
        Path,
        "replace",
        failing_replace,
    )

    with pytest.raises(OSError) as error:
        ImageProcessor.process(
            attachment=ImageAttachment(path=source_path),
            maximum=ImageDimensions(
                width=400,
                height=400,
            ),
            output_path=output_path,
            output_format="JPEG",
        )

    assert error.value is replace_error
    assert source_path.read_bytes() == source_content

    if output_exists:
        assert output_path.read_bytes() == existing_content
    else:
        assert not output_path.exists()

    assert set(tmp_path.iterdir()) == original_entries


def test_process_atomically_replaces_existing_output(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "prepared.jpg"
    original_link = tmp_path / "original.jpg"

    with Image.new("RGB", (800, 600)) as source:
        source.save(source_path)

    source_content = source_path.read_bytes()
    existing_content = b"Original destination content"

    output_path.write_bytes(existing_content)
    original_link.hardlink_to(output_path)

    original_entries = set(tmp_path.iterdir())

    result = ImageProcessor.process(
        attachment=ImageAttachment(path=source_path),
        maximum=ImageDimensions(
            width=400,
            height=400,
        ),
        output_path=output_path,
        output_format="JPEG",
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


def test_atomic_output_cleanup_logs_safe_diagnostic_information(
    tmp_path,
    monkeypatch,
    caplog,
):
    output_path = tmp_path / "output.jpg"
    output_path.write_bytes(b"existing output")

    replace_error = OSError(
        "Sensitive output replacement failure."
    )
    cleanup_error = PermissionError(
        "Sensitive staged output cleanup failure."
    )

    original_unlink = Path.unlink
    cleanup_attempts = []

    def failing_replace(_self, _target):
        raise replace_error

    def failing_unlink(self, *args, **kwargs):
        if self.parent == tmp_path and self.suffix == ".tmp":
            cleanup_attempts.append(self)
            raise cleanup_error

        return original_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "replace", failing_replace)
    monkeypatch.setattr(Path, "unlink", failing_unlink)

    try:
        with Image.new("RGB", (100, 100)) as image:
            with pytest.raises(OSError) as error:
                ImageProcessor._save_image_atomically(
                    image,
                    output_path,
                    "JPEG",
                )

        assert error.value is replace_error
        assert output_path.read_bytes() == b"existing output"

        assert len(cleanup_attempts) == 1
        assert cleanup_attempts[0].is_file()

        assert "Failed to remove staged image output" in caplog.text
        assert "PermissionError" in caplog.text

        assert str(replace_error) not in caplog.text
        assert str(cleanup_error) not in caplog.text
        assert str(tmp_path) not in caplog.text
        assert "Traceback" not in caplog.text

        assert all(
            record.exc_info is None
            for record in caplog.records
        )

    finally:
        for path in cleanup_attempts:
            original_unlink(path, missing_ok=True)
