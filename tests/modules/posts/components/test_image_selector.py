from pathlib import Path

import pytest

from PIL import Image

from PySide6.QtCore import QSize
from PySide6.QtGui import QImageReader, QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QLabel,
    QPushButton,
    QWidget,
)

from socialflow.modules.posts.components.image_selector import ImageSelector
from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.ui.icons import get_icon


def create_test_image(
    path: Path,
    width: int = 200,
    height: int = 100,
) -> None:
    """Create a real image file for image-selector tests."""
    pixmap = QPixmap(width, height)
    assert pixmap.save(str(path))


def test_image_selector_is_widget(qtbot) -> None:
    selector = ImageSelector()
    qtbot.addWidget(selector)

    assert isinstance(selector, QWidget)


def test_image_selector_starts_without_images(qtbot) -> None:
    selector = ImageSelector()
    qtbot.addWidget(selector)

    assert selector.selected_images() == ()
    assert selector.status_label.text() == "No images selected."


def test_image_selector_selects_images(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    selector = ImageSelector()
    qtbot.addWidget(selector)

    first_image = tmp_path / "socialflow-first.jpg"
    second_image = tmp_path / "socialflow-second.png"

    create_test_image(first_image)
    create_test_image(second_image)

    image_paths = (
        str(first_image),
        str(second_image),
    )

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        lambda *args, **kwargs: (list(image_paths), ""),
    )

    selector.select_button.click()

    assert tuple(
        image.path for image in selector.selected_images()
    ) == (
        first_image,
        second_image,
    )

    assert selector.status_label.text() == "2 image(s) selected."
    assert selector.filenames_label.text() == (
        "socialflow-first.jpg\n"
        "socialflow-second.png"
    )


def test_image_selector_keeps_selection_when_dialog_is_cancelled(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    selector = ImageSelector()
    qtbot.addWidget(selector)

    image_path = tmp_path / "socialflow-image.jpg"
    create_test_image(image_path)

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        lambda *args, **kwargs: ([str(image_path)], ""),
    )

    selector.select_button.click()

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        lambda *args, **kwargs: ([], ""),
    )

    selector.select_button.click()

    assert len(selector.selected_images()) == 1
    assert selector.selected_images()[0].path == image_path


def test_image_selector_can_clear_selected_images(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    selector = ImageSelector()
    qtbot.addWidget(selector)

    image_path = tmp_path / "socialflow-image.jpg"
    create_test_image(image_path)

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        lambda *args, **kwargs: ([str(image_path)], ""),
    )

    selector.select_button.click()

    assert len(selector.selected_images()) == 1

    selector.clear_button.click()

    assert selector.selected_images() == ()
    assert selector.status_label.text() == "No images selected."
    assert selector.filenames_label.text() == ""


def test_image_selector_displays_image_preview(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    image_path = tmp_path / "socialflow-image.png"
    create_test_image(image_path)

    selector = ImageSelector()
    qtbot.addWidget(selector)

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        lambda *args, **kwargs: ([str(image_path)], ""),
    )

    selector.select_button.click()

    assert selector.preview_layout.count() == 1

    preview_container = selector.preview_layout.itemAt(0).widget()

    assert preview_container is not None

    preview = preview_container.findChild(QLabel)

    assert preview is not None
    assert preview.pixmap() is not None
    assert not preview.pixmap().isNull()


def test_image_selector_appends_images_from_multiple_selections(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    first_image = tmp_path / "first.jpg"
    second_image = tmp_path / "second.png"

    create_test_image(first_image)
    create_test_image(second_image)

    selections = iter([
        ([str(first_image)], ""),
        ([str(second_image)], ""),
    ])

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        lambda *args, **kwargs: next(selections),
    )

    selector = ImageSelector()
    qtbot.addWidget(selector)

    selector.select_button.click()
    selector.select_button.click()

    assert tuple(
        image.path for image in selector.selected_images()
    ) == (
        first_image,
        second_image,
    )


def test_image_selector_does_not_add_duplicate_images(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    image_path = tmp_path / "socialflow-image.jpg"
    create_test_image(image_path)

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        lambda *args, **kwargs: ([str(image_path)], ""),
    )

    selector = ImageSelector()
    qtbot.addWidget(selector)

    selector.select_button.click()
    selector.select_button.click()

    assert len(selector.selected_images()) == 1
    assert selector.selected_images()[0].path == image_path


def test_image_selector_can_remove_one_selected_image(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    first_image = tmp_path / "first.jpg"
    second_image = tmp_path / "second.png"

    create_test_image(first_image)
    create_test_image(second_image)

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        lambda *args, **kwargs: (
            [str(first_image), str(second_image)],
            "",
        ),
    )

    selector = ImageSelector()
    qtbot.addWidget(selector)

    selector.select_button.click()

    assert selector.preview_layout.count() == 2

    image_to_remove = selector.selected_images()[0]
    selector.remove_image(image_to_remove)

    assert tuple(
        image.path for image in selector.selected_images()
    ) == (second_image,)

    assert selector.status_label.text() == "1 image(s) selected."
    assert selector.filenames_label.text() == "second.png"
    assert selector.preview_layout.count() == 1


def test_image_preview_remove_button_removes_image(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    image_path = tmp_path / "socialflow-image.png"
    create_test_image(image_path)

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        lambda *args, **kwargs: ([str(image_path)], ""),
    )

    selector = ImageSelector()
    qtbot.addWidget(selector)

    selector.select_button.click()

    assert len(selector.selected_images()) == 1
    assert selector.preview_layout.count() == 1

    preview_container = selector.preview_layout.itemAt(0).widget()

    assert preview_container is not None

    remove_button = preview_container.findChild(QPushButton)

    assert remove_button is not None

    remove_button.click()

    assert selector.selected_images() == ()
    assert selector.status_label.text() == "No images selected."
    assert selector.filenames_label.text() == ""
    assert selector.preview_layout.count() == 0


def test_image_selector_rejects_unreadable_image(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    image_path = tmp_path / "invalid-image.jpg"
    image_path.write_text("This is not actually an image.")

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        lambda *args, **kwargs: ([str(image_path)], ""),
    )

    selector = ImageSelector()
    qtbot.addWidget(selector)

    selector.select_button.click()

    assert selector.selected_images() == ()
    assert selector.status_label.text() == "No images selected."
    assert "Unreadable image file" in selector.error_label.text()

def test_image_selector_keeps_valid_images_when_one_is_unreadable(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    valid_image = tmp_path / "valid-image.png"
    invalid_image = tmp_path / "invalid-image.jpg"

    create_test_image(valid_image)
    invalid_image.write_text("This is not actually an image.")

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        lambda *args, **kwargs: (
            [str(valid_image), str(invalid_image)],
            "",
        ),
    )

    selector = ImageSelector()
    qtbot.addWidget(selector)

    selector.select_button.click()

    assert tuple(
        image.path for image in selector.selected_images()
    ) == (valid_image,)

    assert selector.status_label.text() == "1 image(s) selected."
    assert selector.filenames_label.text() == "valid-image.png"
    assert selector.preview_layout.count() == 1
    assert "Unreadable image file" in selector.error_label.text()

def test_image_selector_can_set_selected_images(
    qtbot,
    tmp_path,
) -> None:
    selector = ImageSelector()
    qtbot.addWidget(selector)

    first_path = tmp_path / "first.jpg"
    second_path = tmp_path / "second.png"

    first_path.touch()
    second_path.touch()

    first = ImageAttachment(path=first_path)
    second = ImageAttachment(path=second_path)

    selector.set_selected_images(
        (
            first,
            second,
        )
    )

    assert selector.selected_images() == (
        first,
        second,
    )


def test_image_selector_set_selected_images_updates_display(
    qtbot,
    tmp_path,
) -> None:
    selector = ImageSelector()
    qtbot.addWidget(selector)

    first_path = tmp_path / "first.jpg"
    second_path = tmp_path / "second.png"

    first_path.touch()
    second_path.touch()

    selector.set_selected_images(
        (
            ImageAttachment(path=first_path),
            ImageAttachment(path=second_path),
        )
    )

    assert selector.status_label.text() == "2 image(s) selected."
    assert selector.filenames_label.text() == (
        "first.jpg\n"
        "second.png"
    )

@pytest.mark.parametrize(
    "separate_selections",
    [False, True],
)
@pytest.mark.parametrize(
    "path_type",
    [
        "identical",
        "equivalent",
        "symlink",
        "hardlink",
    ],
)
def test_image_selector_rejects_duplicate_file_aliases(
    qtbot,
    monkeypatch,
    tmp_path: Path,
    separate_selections: bool,
    path_type: str,
) -> None:
    source_path = tmp_path / "source.png"
    other_path = tmp_path / "other.png"

    create_test_image(source_path)
    create_test_image(other_path)

    if path_type == "identical":
        duplicate_path = source_path

    elif path_type == "equivalent":
        nested_directory = tmp_path / "nested"
        nested_directory.mkdir()

        duplicate_path = (
            nested_directory / ".." / source_path.name
        )

    elif path_type == "symlink":
        duplicate_path = tmp_path / "alias.png"
        duplicate_path.symlink_to(source_path)

    else:
        duplicate_path = tmp_path / "alias.png"
        duplicate_path.hardlink_to(source_path)

    if separate_selections:
        selections = iter([
            ([str(source_path)], ""),
            (
                [
                    str(duplicate_path),
                    str(other_path),
                ],
                "",
            ),
        ])

    else:
        selections = iter([
            (
                [
                    str(source_path),
                    str(duplicate_path),
                    str(other_path),
                ],
                "",
            ),
        ])

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        lambda *args, **kwargs: next(selections),
    )

    selector = ImageSelector()
    qtbot.addWidget(selector)

    selector.select_button.click()

    if separate_selections:
        selector.select_button.click()

    assert tuple(
        image.path
        for image in selector.selected_images()
    ) == (
        source_path,
        other_path,
    )

    assert selector.status_label.text() == (
        "2 image(s) selected."
    )

    assert selector.filenames_label.text() == (
        "source.png\nother.png"
    )

    assert selector.preview_layout.count() == 2
    assert selector.error_label.text() == ""

    assert source_path.is_file()
    assert duplicate_path.is_file()
    assert other_path.is_file()

def test_image_selector_reports_all_invalid_files(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    first_invalid = tmp_path / "first-invalid.jpg"
    second_invalid = tmp_path / "second-invalid.png"
    valid_path = tmp_path / "valid.png"
    missing_path = tmp_path / "missing.webp"

    first_invalid.write_text("Invalid JPEG.")
    second_invalid.write_text("Invalid PNG.")
    create_test_image(valid_path)

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        lambda *args, **kwargs: (
            [
                str(first_invalid),
                str(valid_path),
                str(second_invalid),
                str(missing_path),
            ],
            "",
        ),
    )

    selector = ImageSelector()
    qtbot.addWidget(selector)

    selector.select_button.click()

    assert tuple(
        image.path
        for image in selector.selected_images()
    ) == (valid_path,)

    assert selector.preview_layout.count() == 1

    error_lines = selector.error_label.text().splitlines()

    assert len(error_lines) == 3
    assert str(first_invalid) in error_lines[0]
    assert str(second_invalid) in error_lines[1]
    assert str(missing_path) in error_lines[2]


def test_image_selector_clears_previous_validation_errors(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    invalid_path = tmp_path / "invalid.jpg"
    valid_path = tmp_path / "valid.png"

    invalid_path.write_text("Invalid image.")
    create_test_image(valid_path)

    selections = iter([
        ([str(invalid_path)], ""),
        ([str(valid_path)], ""),
    ])

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        lambda *args, **kwargs: next(selections),
    )

    selector = ImageSelector()
    qtbot.addWidget(selector)

    selector.select_button.click()

    assert selector.error_label.text()
    assert selector.selected_images() == ()

    selector.select_button.click()

    assert selector.error_label.text() == ""

    assert tuple(
        image.path
        for image in selector.selected_images()
    ) == (valid_path,)

@pytest.mark.parametrize(
    "failure_type",
    [
        "missing",
        "corrupted",
    ],
)
def test_image_selector_can_remove_image_without_preview(
    qtbot,
    tmp_path: Path,
    failure_type: str,
) -> None:
    unavailable_path = tmp_path / "unavailable.png"
    valid_path = tmp_path / "valid.png"

    create_test_image(unavailable_path)
    create_test_image(valid_path)

    unavailable_image = ImageAttachment(
        path=unavailable_path,
    )

    valid_image = ImageAttachment(
        path=valid_path,
    )

    if failure_type == "missing":
        unavailable_path.unlink()
    else:
        unavailable_path.write_bytes(b"Invalid image.")

    selector = ImageSelector()
    qtbot.addWidget(selector)

    selector.set_selected_images(
        (
            unavailable_image,
            valid_image,
        )
    )

    assert selector.selected_images() == (
        unavailable_image,
        valid_image,
    )

    assert selector.preview_layout.count() == 2

    preview_container = (
        selector.preview_layout.itemAt(0).widget()
    )

    assert preview_container is not None

    assert preview_container.property("image_path") == (
        str(unavailable_path)
    )

    preview = preview_container.findChild(QLabel)

    assert preview is not None
    assert preview.text() == "Preview unavailable."

    remove_button = preview_container.findChild(
        QPushButton
    )

    assert remove_button is not None

    with qtbot.waitSignal(selector.selection_changed):
        remove_button.click()

    assert selector.selected_images() == (
        valid_image,
    )

    assert selector.preview_layout.count() == 1

    assert selector.status_label.text() == (
        "1 image(s) selected."
    )

    assert selector.filenames_label.text() == (
        "valid.png"
    )

    assert valid_path.is_file()

    if failure_type == "missing":
        assert not unavailable_path.exists()
    else:
        assert unavailable_path.read_bytes() == (
            b"Invalid image."
        )

@pytest.mark.parametrize(
    ("width", "height", "expected_width", "expected_height"),
    [
        (2400, 1200, 120, 60),
        (1200, 2400, 60, 120),
        (2400, 2400, 120, 120),
        (80, 40, 80, 40),
        (40, 80, 40, 80),
        (2400, 10, 120, 1),
        (10, 2400, 1, 120),
    ],
)
def test_image_selector_requests_bounded_preview_decoding(
    qtbot,
    monkeypatch,
    tmp_path: Path,
    width: int,
    height: int,
    expected_width: int,
    expected_height: int,
) -> None:
    image_path = tmp_path / "source.png"

    create_test_image(
        image_path,
        width=width,
        height=height,
    )

    requested_sizes: list[QSize] = []

    original_read = QImageReader.read

    def record_read(reader: QImageReader):
        requested_sizes.append(
            reader.scaledSize()
        )

        return original_read(reader)

    monkeypatch.setattr(
        QImageReader,
        "read",
        record_read,
    )

    selector = ImageSelector()
    qtbot.addWidget(selector)

    selector.set_selected_images(
        (ImageAttachment(path=image_path),)
    )

    expected_size = QSize(
        expected_width,
        expected_height,
    )

    assert requested_sizes == [expected_size]

    assert selector.preview_layout.count() == 1

    preview_container = (
        selector.preview_layout.itemAt(0).widget()
    )

    assert preview_container is not None

    preview = preview_container.findChild(QLabel)

    assert preview is not None

    thumbnail = preview.pixmap()

    assert thumbnail is not None
    assert not thumbnail.isNull()
    assert thumbnail.size() == expected_size

@pytest.mark.parametrize(
    ("width", "height", "should_decode"),
    [
        (100, 100, True),
        (101, 100, False),
        (100, 101, False),
        (200, 200, False),
    ],
)
def test_image_selector_enforces_preview_pixel_limit(
    qtbot,
    monkeypatch,
    tmp_path: Path,
    width: int,
    height: int,
    should_decode: bool,
) -> None:
    image_path = tmp_path / "source.png"

    create_test_image(
        image_path,
        width=width,
        height=height,
    )

    monkeypatch.setattr(
        Image,
        "MAX_IMAGE_PIXELS",
        10_000,
    )

    read_calls: list[QSize] = []

    original_read = QImageReader.read

    def record_read(reader: QImageReader):
        read_calls.append(reader.size())

        return original_read(reader)

    monkeypatch.setattr(
        QImageReader,
        "read",
        record_read,
    )

    selector = ImageSelector()
    qtbot.addWidget(selector)

    attachment = ImageAttachment(path=image_path)

    selector.set_selected_images((attachment,))

    assert selector.selected_images() == (
        attachment,
    )

    assert selector.preview_layout.count() == 1

    preview_container = (
        selector.preview_layout.itemAt(0).widget()
    )

    assert preview_container is not None

    preview = preview_container.findChild(QLabel)

    assert preview is not None

    if should_decode:
        assert read_calls == [QSize(width, height)]
        assert not preview.pixmap().isNull()
    else:
        assert read_calls == []
        assert preview.text() == "Preview unavailable."

    assert preview_container.findChild(
        QPushButton
    ) is not None

    assert image_path.is_file()

@pytest.mark.parametrize(
    "operation",
    [
        "cancel",
        "duplicate",
        "invalid",
        "remove_unselected",
        "set_unchanged",
        "clear_empty",
    ],
)
def test_image_selector_does_not_emit_for_unchanged_selection(
    qtbot,
    monkeypatch,
    tmp_path: Path,
    operation: str,
) -> None:
    source_path = tmp_path / "source.png"
    other_path = tmp_path / "other.png"
    invalid_path = tmp_path / "invalid.jpg"

    create_test_image(source_path)
    create_test_image(other_path)
    invalid_path.write_bytes(b"Invalid image.")

    source = ImageAttachment(path=source_path)
    other = ImageAttachment(path=other_path)

    selector = ImageSelector()
    qtbot.addWidget(selector)

    initial_images = (
        ()
        if operation == "clear_empty"
        else (source,)
    )

    selector.set_selected_images(initial_images)

    emitted_selections = []

    selector.selection_changed.connect(
        lambda: emitted_selections.append(
            selector.selected_images()
        )
    )

    if operation in ("cancel", "duplicate", "invalid"):
        file_paths = {
            "cancel": [],
            "duplicate": [str(source_path)],
            "invalid": [str(invalid_path)],
        }

        monkeypatch.setattr(
            QFileDialog,
            "getOpenFileNames",
            lambda *args, **kwargs: (
                file_paths[operation],
                "",
            ),
        )

        selector.select_button.click()

    elif operation == "remove_unselected":
        selector.remove_image(other)

    elif operation == "set_unchanged":
        selector.set_selected_images(initial_images)

    else:
        selector.clear_button.click()

    assert selector.selected_images() == initial_images
    assert emitted_selections == []

    if operation == "invalid":
        assert "Unreadable image file" in (
            selector.error_label.text()
        )


def test_image_selector_emits_once_per_selection_change(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    first_path = tmp_path / "first.png"
    second_path = tmp_path / "second.png"

    create_test_image(first_path)
    create_test_image(second_path)

    first = ImageAttachment(path=first_path)
    second = ImageAttachment(path=second_path)

    selector = ImageSelector()
    qtbot.addWidget(selector)

    emitted_selections = []

    selector.selection_changed.connect(
        lambda: emitted_selections.append(
            selector.selected_images()
        )
    )

    selector.set_selected_images((first,))

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        lambda *args, **kwargs: (
            [str(second_path)],
            "",
        ),
    )

    selector.select_button.click()
    selector.remove_image(first)
    selector.clear_button.click()

    assert emitted_selections == [
        (first,),
        (first, second),
        (second,),
        (),
    ]

@pytest.mark.parametrize(
    "operation",
    [
        "select",
        "remove",
        "clear",
    ],
)
def test_image_selector_blocks_interactive_operations_when_disabled(
    qtbot,
    monkeypatch,
    tmp_path: Path,
    operation: str,
) -> None:
    first_path = tmp_path / "first.png"
    second_path = tmp_path / "second.png"

    create_test_image(first_path)
    create_test_image(second_path)

    first = ImageAttachment(path=first_path)

    selector = ImageSelector()
    qtbot.addWidget(selector)
    selector.set_selected_images((first,))

    dialog_calls = []
    emitted_selections = []

    def open_file_dialog(*_args, **_kwargs):
        dialog_calls.append(True)
        return [str(second_path)], ""

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        open_file_dialog,
    )

    selector.selection_changed.connect(
        lambda: emitted_selections.append(
            selector.selected_images()
        )
    )

    selector.setEnabled(False)

    if operation == "select":
        selector._select_images()
    elif operation == "remove":
        selector.remove_image(first)
    else:
        selector._clear_images()

    assert selector.selected_images() == (first,)
    assert dialog_calls == []
    assert emitted_selections == []


def test_image_selector_discards_dialog_result_when_disabled(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    first_path = tmp_path / "first.png"
    second_path = tmp_path / "second.png"

    create_test_image(first_path)
    create_test_image(second_path)

    first = ImageAttachment(path=first_path)

    selector = ImageSelector()
    qtbot.addWidget(selector)
    selector.set_selected_images((first,))

    emitted_selections = []

    selector.selection_changed.connect(
        lambda: emitted_selections.append(
            selector.selected_images()
        )
    )

    def open_file_dialog(*_args, **_kwargs):
        selector.setEnabled(False)
        return [str(second_path)], ""

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        open_file_dialog,
    )

    selector.select_button.click()

    assert not selector.isEnabled()
    assert selector.selected_images() == (first,)
    assert emitted_selections == []


def test_image_selector_allows_programmatic_restoration_when_disabled(
    qtbot,
    tmp_path: Path,
) -> None:
    image_path = tmp_path / "source.png"
    create_test_image(image_path)

    attachment = ImageAttachment(path=image_path)

    selector = ImageSelector()
    qtbot.addWidget(selector)
    selector.setEnabled(False)

    emitted_selections = []

    selector.selection_changed.connect(
        lambda: emitted_selections.append(
            selector.selected_images()
        )
    )

    selector.set_selected_images((attachment,))

    assert selector.selected_images() == (attachment,)
    assert not selector.isEnabled()

    selector.set_selected_images(())

    assert selector.selected_images() == ()
    assert not selector.isEnabled()
    assert emitted_selections == [
        (attachment,),
        (),
    ]

def test_image_selector_discards_dialog_result_after_disable_cycle(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    first_path = tmp_path / "first.png"
    second_path = tmp_path / "second.png"

    create_test_image(first_path)
    create_test_image(second_path)

    first = ImageAttachment(path=first_path)

    selector = ImageSelector()
    qtbot.addWidget(selector)
    selector.set_selected_images((first,))

    emitted_selections = []

    selector.selection_changed.connect(
        lambda: emitted_selections.append(
            selector.selected_images()
        )
    )

    def open_file_dialog(*_args, **_kwargs):
        selector.setEnabled(False)
        selector.setEnabled(True)

        return [str(second_path)], ""

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        open_file_dialog,
    )

    selector.select_button.click()

    assert selector.isEnabled()
    assert selector.selected_images() == (first,)
    assert emitted_selections == []

@pytest.mark.parametrize(
    "operation",
    [
        "parent_disable_cycle",
        "restore_draft",
        "clear_draft",
    ],
)
def test_image_selector_discards_stale_dialog_results(
    qtbot,
    monkeypatch,
    tmp_path: Path,
    operation: str,
) -> None:
    first_path = tmp_path / "first.png"
    second_path = tmp_path / "second.png"
    third_path = tmp_path / "third.png"

    create_test_image(first_path)
    create_test_image(second_path)
    create_test_image(third_path)

    first = ImageAttachment(path=first_path)
    third = ImageAttachment(path=third_path)

    parent = QWidget()
    qtbot.addWidget(parent)

    selector = ImageSelector(parent)
    selector.set_selected_images((first,))

    emitted_selections = []

    selector.selection_changed.connect(
        lambda: emitted_selections.append(
            selector.selected_images()
        )
    )

    def open_file_dialog(*_args, **_kwargs):
        if operation == "parent_disable_cycle":
            parent.setEnabled(False)
            parent.setEnabled(True)

        elif operation == "restore_draft":
            selector.set_selected_images((third,))

        else:
            selector.set_selected_images(())

        return [str(second_path)], ""

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        open_file_dialog,
    )

    selector.select_button.click()

    expected_images = {
        "parent_disable_cycle": (first,),
        "restore_draft": (third,),
        "clear_draft": (),
    }[operation]

    expected_signals = {
        "parent_disable_cycle": [],
        "restore_draft": [(third,)],
        "clear_draft": [()],
    }[operation]

    assert selector.isEnabled()
    assert selector.selected_images() == expected_images
    assert emitted_selections == expected_signals

@pytest.mark.parametrize(
    ("button_name", "icon_name", "text"),
    (
        ("select_button", "image-plus", "Add images"),
        ("clear_button", "clear", "Clear images"),
    ),
)
def test_image_selector_action_button_icons(
    qtbot,
    button_name: str,
    icon_name: str,
    text: str,
) -> None:
    selector = ImageSelector()
    qtbot.addWidget(selector)

    button = getattr(selector, button_name)
    size = QSize(18, 18)

    assert button.text() == text
    assert button.iconSize() == size
    assert not button.icon().isNull()
    assert (
        button.icon().pixmap(size).toImage()
        == get_icon(icon_name).pixmap(size).toImage()
    )


def test_image_selector_remove_button_icon(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    selector = ImageSelector()
    qtbot.addWidget(selector)

    image_path = tmp_path / "socialflow-icon-test.png"
    create_test_image(image_path)

    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileNames",
        lambda *args, **kwargs: ([str(image_path)], ""),
    )

    selector.select_button.click()

    assert len(selector.selected_images()) == 1

    remove_buttons = [
        button
        for button in selector.findChildren(QPushButton)
        if button.text() == "Remove"
    ]

    assert len(remove_buttons) == 1

    button = remove_buttons[0]
    size = QSize(18, 18)

    assert button.iconSize() == size
    assert not button.icon().isNull()
    assert (
        button.icon().pixmap(size).toImage()
        == get_icon("close").pixmap(size).toImage()
    )