"""MainWindow basic tests."""

from unittest.mock import (
    patch,
)
from PySide6.QtWidgets import QMainWindow
from socialflow.ui.main_content import MainContent
from socialflow.ui.main_window import MainWindow


def test_main_window_is_qt_main_window(qtbot) -> None:
    window = MainWindow()

    qtbot.addWidget(window)

    assert isinstance(window, QMainWindow)


def test_main_window_has_socialflow_title(qtbot) -> None:
    window = MainWindow()

    qtbot.addWidget(window)

    assert window.windowTitle() == "SocialFlow"


def test_main_window_has_initial_size(qtbot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)

    assert window.width() == 1200
    assert window.height() == 800


def test_main_window_has_central_widget(qtbot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)

    assert isinstance(window.centralWidget(), MainContent)


def test_main_window_shuts_down_accounts_page_on_close(qtbot) -> None:
    """Closing the main window shuts down WordPress verification."""
    window = MainWindow()
    qtbot.addWidget(window)

    with patch.object(
        window.main_content.accounts_page,
        "shutdown",
    ) as shutdown:
        window.close()

    shutdown.assert_called_once_with()


def test_main_window_closes_without_initialized_content(
    qtbot,
) -> None:
    """Allow a partially initialized window to close safely."""
    window = MainWindow.__new__(MainWindow)
    QMainWindow.__init__(window)

    qtbot.addWidget(window)

    assert not hasattr(window, "main_content")
    assert window.close()


def test_main_window_closes_with_partially_initialized_content(
    qtbot,
    monkeypatch,
) -> None:
    """Closing tolerates content whose child pages are incomplete."""

    window = MainWindow()
    qtbot.addWidget(window)

    class PartialContent:
        pass

    monkeypatch.setattr(
        window,
        "main_content",
        PartialContent(),
    )

    assert window.close()
