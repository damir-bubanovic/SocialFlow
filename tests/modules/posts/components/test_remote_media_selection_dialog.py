from unittest.mock import Mock, patch
import pytest

import struct
import zlib
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply

from PySide6.QtWidgets import QDialog

from socialflow.modules.posts.models.remote_media import RemoteMedia
from socialflow.core.destination import (
    PublishingDestination,
)
from socialflow.modules.posts.components.remote_media_selection_dialog import (
    RemoteMediaSelectionDialog,
)


@pytest.fixture(autouse=True)
def isolate_thumbnail_network():
    """Prevent real network requests during dialog unit tests."""
    with patch.object(
        QNetworkAccessManager,
        "get",
        side_effect=lambda *_args, **_kwargs: Mock(),
    ):
        yield


def make_media(
    media_id: int = 123,
    title: str = "Example photo",
) -> RemoteMedia:
    return RemoteMedia(
        remote_id=media_id,
        destination=PublishingDestination.WORDPRESS,
        source_url=f"https://example.com/uploads/{media_id}.jpg",
        title=title,
    )

def make_png_bytes() -> bytes:
    """Create a small valid RGB PNG using the standard library."""
    width = 8
    height = 8

    pixel = bytes((51, 102, 153))
    row = b"\x00" + pixel * width
    compressed = zlib.compress(row * height)

    def chunk(chunk_type: bytes, data: bytes) -> bytes:
        payload = chunk_type + data
        return (
            struct.pack(">I", len(data))
            + payload
            + struct.pack(">I", zlib.crc32(payload) & 0xFFFFFFFF)
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(
            b"IHDR",
            struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0),
        )
        + chunk(b"IDAT", compressed)
        + chunk(b"IEND", b"")
    )


def test_dialog_starts_without_selection(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    assert dialog.media_list.count() == 0
    assert dialog.selected_media() is None
    assert dialog.selected_media_id() is None
    assert not dialog.select_button.isEnabled()


def test_dialog_displays_media(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    dialog.show_media((
        make_media(123, "Example photo"),
        make_media(456, "Banner"),
    ))

    assert dialog.media_list.count() == 2
    assert dialog.media_list.item(0).text() == (
        "Example photo (ID 123)"
    )
    assert dialog.media_list.item(1).text() == (
        "Banner (ID 456)"
    )
    assert dialog.selected_media_id() is None
    assert not dialog.select_button.isEnabled()


def test_dialog_selects_media(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    media = make_media(456, "Banner")
    dialog.show_media((make_media(), media))

    dialog.media_list.setCurrentRow(1)

    assert dialog.selected_media() == media
    assert dialog.selected_media_id() == 456
    assert dialog.select_button.isEnabled()


def test_dialog_accepts_selected_media(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    dialog.show_media((make_media(123),))
    dialog.media_list.setCurrentRow(0)
    dialog.select_button.click()

    assert dialog.result() == QDialog.DialogCode.Accepted
    assert dialog.selected_media_id() == 123


def test_dialog_does_not_accept_without_selection(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    dialog.show_media((make_media(),))
    dialog._accept_selected()

    assert dialog.result() != QDialog.DialogCode.Accepted


def test_dialog_shows_loading(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    dialog.show_media((make_media(),))
    dialog.show_loading()

    assert dialog.media_list.count() == 0
    assert not dialog.select_button.isEnabled()
    assert "Loading" in dialog.status_label.text()


def test_dialog_shows_empty_results(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    dialog.show_media(())

    assert dialog.media_list.count() == 0
    assert not dialog.select_button.isEnabled()
    assert "No WordPress images" in dialog.status_label.text()


def test_dialog_shows_error(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    dialog.show_media((make_media(),))
    dialog.show_error("Connection failed")

    assert dialog.media_list.count() == 0
    assert dialog.selected_media_id() is None
    assert not dialog.select_button.isEnabled()
    assert "Connection failed" in dialog.status_label.text()


def test_dialog_handles_untitled_media(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    dialog.show_media((make_media(title=""),))

    assert dialog.media_list.item(0).text() == (
        "Untitled image (ID 123)"
    )


def test_dialog_displays_selected_image_details(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    dialog.show_media((
        make_media(123, "Example photo"),
        make_media(456, "Banner"),
    ))

    assert dialog.details_label.text() == "No image selected."

    dialog.media_list.setCurrentRow(1)

    assert dialog.details_label.text() == (
        "Title: Banner\n"
        "Media ID: 456\n"
        "URL: https://example.com/uploads/456.jpg"
    )


def test_dialog_updates_details_when_selection_changes(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    dialog.show_media((
        make_media(123, "Example photo"),
        make_media(456, "Banner"),
    ))

    dialog.media_list.setCurrentRow(0)
    assert "Media ID: 123" in dialog.details_label.text()

    dialog.media_list.setCurrentRow(1)
    assert "Media ID: 456" in dialog.details_label.text()
    assert "Media ID: 123" not in dialog.details_label.text()

    dialog.media_list.clearSelection()
    dialog.media_list.setCurrentRow(-1)

    assert dialog.details_label.text() == "No image selected."
    assert not dialog.select_button.isEnabled()


def test_dialog_clears_details_during_loading_and_error(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    dialog.show_media((make_media(123),))
    dialog.media_list.setCurrentRow(0)

    assert "Media ID: 123" in dialog.details_label.text()

    dialog.show_loading()

    assert dialog.details_label.text() == "No image selected."

    dialog.show_error("Connection failed")

    assert dialog.details_label.text() == "No image selected."
    assert not dialog.select_button.isEnabled()

def test_dialog_preview_starts_empty(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    assert dialog.preview_label.text() == "No preview available."
    assert dialog.preview_label.pixmap().isNull()


def test_dialog_clears_preview_when_loading(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    dialog.show_media((make_media(123),))
    dialog.media_list.setCurrentRow(0)

    assert dialog.preview_label.text() == "Loading preview..."

    dialog.show_loading()

    assert dialog.preview_label.text() == "No preview available."
    assert dialog.preview_label.pixmap().isNull()


def test_dialog_cancels_preview_when_selection_cleared(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    dialog.show_media((make_media(123),))
    dialog.media_list.setCurrentRow(0)

    dialog.media_list.setCurrentRow(-1)

    assert dialog.preview_label.text() == "No preview available."
    assert dialog._thumbnail_reply is None

def test_dialog_cancels_thumbnail_request_on_reject(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    initial_request_id = dialog._thumbnail_request_id

    dialog.reject()

    assert dialog.result() == QDialog.DialogCode.Rejected
    assert dialog._thumbnail_request_id == initial_request_id + 1
    assert dialog._thumbnail_reply is None

def test_dialog_displays_successful_thumbnail(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    dialog.show_media((make_media(123),))
    dialog.media_list.setCurrentRow(0)

    request_id = dialog._thumbnail_request_id

    reply = Mock()
    reply.error.return_value = QNetworkReply.NetworkError.NoError
    reply.bytesAvailable.return_value = 0
    reply.readAll.return_value = make_png_bytes()

    dialog._on_thumbnail_finished(reply, request_id, 123)

    assert not dialog.preview_label.pixmap().isNull()
    assert dialog.preview_label.text() == ""
    reply.deleteLater.assert_called_once_with()


def test_dialog_handles_invalid_thumbnail_data(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    dialog.show_media((make_media(123),))
    dialog.media_list.setCurrentRow(0)

    request_id = dialog._thumbnail_request_id

    reply = Mock()
    reply.error.return_value = QNetworkReply.NetworkError.NoError
    reply.bytesAvailable.return_value = 0
    reply.readAll.return_value = b"not an image"

    dialog._on_thumbnail_finished(reply, request_id, 123)

    assert dialog.preview_label.text() == "Preview unavailable."
    assert dialog.preview_label.pixmap().isNull()
    reply.deleteLater.assert_called_once_with()


def test_dialog_handles_thumbnail_network_error(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    dialog.show_media((make_media(123),))
    dialog.media_list.setCurrentRow(0)

    request_id = dialog._thumbnail_request_id

    reply = Mock()
    reply.error.return_value = (
        QNetworkReply.NetworkError.ConnectionRefusedError
    )

    dialog._on_thumbnail_finished(reply, request_id, 123)

    assert dialog.preview_label.text() == "Preview unavailable."
    assert dialog.preview_label.pixmap().isNull()
    reply.readAll.assert_not_called()
    reply.deleteLater.assert_called_once_with()


def test_dialog_ignores_stale_thumbnail_response(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    dialog.show_media((
        make_media(123),
        make_media(456),
    ))

    dialog.media_list.setCurrentRow(0)
    stale_request_id = dialog._thumbnail_request_id

    dialog.media_list.setCurrentRow(1)

    reply = Mock()

    dialog._on_thumbnail_finished(reply, stale_request_id, 123)

    assert dialog.selected_media_id() == 456
    assert dialog.preview_label.text() == "Loading preview..."
    reply.readAll.assert_not_called()
    reply.deleteLater.assert_called_once_with()

def test_dialog_clears_previous_thumbnail_on_new_selection(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    dialog.show_media((
        make_media(123),
        make_media(456),
    ))

    dialog.media_list.setCurrentRow(0)

    reply = Mock()
    reply.error.return_value = QNetworkReply.NetworkError.NoError
    reply.bytesAvailable.return_value = 0
    reply.readAll.return_value = make_png_bytes()

    dialog._on_thumbnail_finished(
        reply,
        dialog._thumbnail_request_id,
        123,
    )

    assert not dialog.preview_label.pixmap().isNull()

    dialog.media_list.setCurrentRow(1)

    assert dialog.preview_label.text() == "Loading preview..."
    assert dialog.preview_label.pixmap().isNull()

def test_thumbnail_request_enforces_network_security(qtbot):
    from PySide6.QtNetwork import QNetworkRequest
    from unittest.mock import patch

    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    with patch.object(
        dialog._network_manager,
        "get",
    ) as get:
        dialog.show_media((make_media(123),))
        dialog.media_list.setCurrentRow(0)

        get.assert_called_once()

        request = get.call_args.args[0]

        assert request.transferTimeout() == 15000

        assert request.attribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute
        ) == QNetworkRequest.RedirectPolicy.ManualRedirectPolicy

def test_thumbnail_request_limits_read_buffer(qtbot):
    from unittest.mock import patch

    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    with patch.object(
        dialog._network_manager,
        "get",
    ) as get:
        dialog.show_media((make_media(123),))
        dialog.media_list.setCurrentRow(0)

        reply = get.return_value

        reply.setReadBufferSize.assert_called_once_with(
            5 * 1024 * 1024 + 1
        )


def test_dialog_rejects_oversized_thumbnail_response(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    dialog.show_media((make_media(123),))
    dialog.media_list.setCurrentRow(0)

    reply = Mock()
    reply.error.return_value = QNetworkReply.NetworkError.NoError
    reply.bytesAvailable.return_value = 5 * 1024 * 1024 + 1

    dialog._on_thumbnail_finished(
        reply,
        dialog._thumbnail_request_id,
        123,
    )

    assert dialog.preview_label.text() == "Preview unavailable."
    assert dialog.preview_label.pixmap().isNull()
    assert dialog.selected_media_id() == 123
    assert dialog.select_button.isEnabled()

    reply.readAll.assert_not_called()
    reply.deleteLater.assert_called_once_with()

def test_dialog_aborts_oversized_active_thumbnail(qtbot):
    from unittest.mock import patch

    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    with patch.object(dialog._network_manager, "get") as get:
        dialog.show_media((make_media(123),))
        dialog.media_list.setCurrentRow(0)

        reply = get.return_value
        request_id = dialog._thumbnail_request_id

        reply.bytesAvailable.return_value = (
            dialog.MAX_PREVIEW_BYTES + 1
        )

        dialog._check_thumbnail_size(reply, request_id)

        reply.abort.assert_called_once_with()
        reply.deleteLater.assert_called_once_with()
        reply.readAll.assert_not_called()

        assert dialog._thumbnail_reply is None
        assert dialog._thumbnail_request_id == request_id + 1
        assert dialog.preview_label.text() == "Preview unavailable."
        assert dialog.preview_label.pixmap().isNull()
        assert dialog.selected_media_id() == 123
        assert dialog.select_button.isEnabled()


def test_dialog_preserves_thumbnail_at_size_limit(qtbot):
    from unittest.mock import patch

    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    with patch.object(dialog._network_manager, "get") as get:
        dialog.show_media((make_media(123),))
        dialog.media_list.setCurrentRow(0)

        reply = get.return_value
        request_id = dialog._thumbnail_request_id

        reply.bytesAvailable.return_value = (
            dialog.MAX_PREVIEW_BYTES
        )

        dialog._check_thumbnail_size(reply, request_id)

        reply.abort.assert_not_called()
        reply.deleteLater.assert_not_called()

        assert dialog._thumbnail_reply is reply
        assert dialog._thumbnail_request_id == request_id
        assert dialog.preview_label.text() == "Loading preview..."


def test_dialog_ignores_stale_thumbnail_size_check(qtbot):
    from unittest.mock import patch

    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    stale_reply = Mock()
    current_reply = Mock()

    with patch.object(
        dialog._network_manager,
        "get",
        side_effect=[stale_reply, current_reply],
    ):
        dialog.show_media((
            make_media(123),
            make_media(456),
        ))

        dialog.media_list.setCurrentRow(0)
        stale_request_id = dialog._thumbnail_request_id

        dialog.media_list.setCurrentRow(1)
        current_request_id = dialog._thumbnail_request_id

        stale_reply.bytesAvailable.return_value = (
            dialog.MAX_PREVIEW_BYTES + 1
        )

        dialog._check_thumbnail_size(
            stale_reply,
            stale_request_id,
        )

        stale_reply.bytesAvailable.assert_not_called()
        stale_reply.abort.assert_called_once_with()
        current_reply.abort.assert_not_called()
        current_reply.deleteLater.assert_not_called()

        assert dialog._thumbnail_reply is current_reply
        assert dialog._thumbnail_request_id == current_request_id
        assert dialog.selected_media_id() == 456
        assert dialog.preview_label.text() == "Loading preview..."


def test_dialog_rejects_oversized_thumbnail_payload(qtbot):
    from unittest.mock import patch

    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    with patch.object(dialog._network_manager, "get") as get:
        dialog.show_media((make_media(123),))
        dialog.media_list.setCurrentRow(0)

        reply = get.return_value
        reply.error.return_value = QNetworkReply.NetworkError.NoError
        reply.bytesAvailable.return_value = 0
        reply.readAll.return_value = (
            b"x" * (dialog.MAX_PREVIEW_BYTES + 1)
        )

        dialog._on_thumbnail_finished(
            reply,
            dialog._thumbnail_request_id,
            123,
        )

        assert dialog.preview_label.text() == "Preview unavailable."
        assert dialog.preview_label.pixmap().isNull()
        assert dialog._thumbnail_reply is None
        assert dialog.selected_media_id() == 123
        assert dialog.select_button.isEnabled()

        reply.readAll.assert_called_once_with()
        reply.deleteLater.assert_called_once_with()

def test_dialog_rejects_oversized_thumbnail_dimensions(qtbot):
    from unittest.mock import patch

    from PySide6.QtCore import QSize

    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    with patch.object(dialog._network_manager, "get") as get:
        dialog.show_media((make_media(123),))
        dialog.media_list.setCurrentRow(0)

        reply = get.return_value
        reply.error.return_value = QNetworkReply.NetworkError.NoError
        reply.bytesAvailable.return_value = 0
        reply.readAll.return_value = make_png_bytes()

        with patch(
            "PySide6.QtGui.QImageReader.size",
            return_value=QSize(100000, 100000),
        ):
            dialog._on_thumbnail_finished(
                reply,
                dialog._thumbnail_request_id,
                123,
            )

        assert dialog.preview_label.text() == "Preview unavailable."
        assert dialog.preview_label.pixmap().isNull()
        assert dialog.selected_media_id() == 123
        assert dialog.select_button.isEnabled()

        reply.deleteLater.assert_called_once_with()

@pytest.mark.parametrize(
    ("width", "height"),
    [
        (0, 100),
        (100, 0),
        (-1, 100),
        (100, -1),
        (8193, 100),
        (100, 8193),
        (4001, 4000),
        (4000, 4001),
        (8192, 8192),
    ],
)
def test_dialog_rejects_invalid_thumbnail_dimensions(
        qtbot,
        width: int,
        height: int,
):
    from unittest.mock import patch

    from PySide6.QtCore import QSize

    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    with patch.object(dialog._network_manager, "get") as get:
        dialog.show_media((make_media(123),))
        dialog.media_list.setCurrentRow(0)

        reply = get.return_value
        reply.error.return_value = QNetworkReply.NetworkError.NoError
        reply.bytesAvailable.return_value = 0
        reply.readAll.return_value = make_png_bytes()

        with (
            patch(
                "PySide6.QtGui.QImageReader.size",
                return_value=QSize(width, height),
            ),
            patch(
                "PySide6.QtGui.QImageReader.read",
            ) as read,
        ):
            dialog._on_thumbnail_finished(
                reply,
                dialog._thumbnail_request_id,
                123,
            )

            read.assert_not_called()

        assert dialog.preview_label.text() == "Preview unavailable."
        assert dialog.preview_label.pixmap().isNull()
        assert dialog.selected_media_id() == 123
        assert dialog.select_button.isEnabled()

        reply.deleteLater.assert_called_once_with()


@pytest.mark.parametrize(
    ("width", "height"),
    [
        (1, 1),
        (8192, 100),
        (100, 8192),
        (4000, 4000),
    ],
)
def test_dialog_accepts_thumbnail_dimension_boundaries(
        qtbot,
        width: int,
        height: int,
):
    from unittest.mock import patch

    from PySide6.QtCore import QSize

    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    with patch.object(dialog._network_manager, "get") as get:
        dialog.show_media((make_media(123),))
        dialog.media_list.setCurrentRow(0)

        reply = get.return_value
        reply.error.return_value = QNetworkReply.NetworkError.NoError
        reply.bytesAvailable.return_value = 0
        reply.readAll.return_value = make_png_bytes()

        with patch(
            "PySide6.QtGui.QImageReader.size",
            return_value=QSize(width, height),
        ):
            dialog._on_thumbnail_finished(
                reply,
                dialog._thumbnail_request_id,
                123,
            )

        assert not dialog.preview_label.pixmap().isNull()
        assert dialog.selected_media_id() == 123
        assert dialog.select_button.isEnabled()

        reply.deleteLater.assert_called_once_with()

def test_dialog_renders_remote_metadata_as_plain_text(qtbot):
    from unittest.mock import patch

    from PySide6.QtCore import Qt

    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    media = RemoteMedia(
        remote_id=123,
        destination=PublishingDestination.WORDPRESS,
        source_url="https://example.com/photo.jpg",
        title="<b>Remote image</b>",
    )

    with patch.object(dialog._network_manager, "get"):
        dialog.show_media((media,))
        dialog.media_list.setCurrentRow(0)

        assert dialog.details_label.textFormat() == (
            Qt.TextFormat.PlainText
        )
        assert "<b>Remote image</b>" in dialog.details_label.text()
        assert dialog.selected_media_id() == 123
        assert dialog.select_button.isEnabled()

def test_dialog_renders_error_message_as_plain_text(qtbot):
    from PySide6.QtCore import Qt

    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    message = "<b>Remote error</b>"

    dialog.show_error(message)

    assert dialog.status_label.textFormat() == (
        Qt.TextFormat.PlainText
    )
    assert message in dialog.status_label.text()


def test_dialog_escapes_remote_media_tooltip(qtbot):
    from unittest.mock import patch

    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    media = RemoteMedia(
        remote_id=123,
        destination=PublishingDestination.WORDPRESS,
        source_url="https://example.com/photo.jpg?a=1&b=2",
        title="Photo",
    )

    with patch.object(dialog._network_manager, "get"):
        dialog.show_media((media,))

        tooltip = dialog.media_list.item(0).toolTip()

        assert tooltip == (
            "<qt>https://example.com/photo.jpg?a=1&amp;b=2</qt>"
        )

def test_dialog_handles_synchronous_thumbnail_abort(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    with patch.object(dialog._network_manager, "get") as get:
        dialog.show_media((make_media(123),))
        dialog.media_list.setCurrentRow(0)

        reply = get.return_value
        request_id = dialog._thumbnail_request_id

        reply.abort.side_effect = (
            lambda: dialog._on_thumbnail_finished(
                reply,
                request_id,
                123,
            )
        )

        dialog.media_list.setCurrentRow(-1)

        reply.abort.assert_called_once_with()
        reply.readAll.assert_not_called()

        assert dialog._thumbnail_reply is None
        assert dialog._thumbnail_request_id > request_id
        assert dialog.selected_media_id() is None
        assert not dialog.select_button.isEnabled()
        assert dialog.preview_label.text() == "No preview available."
        assert dialog.preview_label.pixmap().isNull()


def test_dialog_reject_cancels_active_thumbnail(qtbot):
    dialog = RemoteMediaSelectionDialog()
    qtbot.addWidget(dialog)

    with patch.object(dialog._network_manager, "get") as get:
        dialog.show_media((make_media(123),))
        dialog.media_list.setCurrentRow(0)

        reply = get.return_value
        request_id = dialog._thumbnail_request_id

        dialog.reject()

        reply.abort.assert_called_once_with()
        reply.deleteLater.assert_called_once_with()

        assert dialog._thumbnail_reply is None
        assert dialog._thumbnail_request_id > request_id
        assert dialog.result() == QDialog.DialogCode.Rejected