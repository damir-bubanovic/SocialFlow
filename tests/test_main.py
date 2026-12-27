import pytest
import logging
import os
import stat
from PySide6.QtWidgets import QApplication

from socialflow.main import create_application, run
from socialflow.ui.main_window import MainWindow


def test_create_application_creates_main_window(qtbot) -> None:
    application = QApplication.instance()

    window = create_application()

    qtbot.addWidget(window)

    assert application is not None
    assert application.applicationName() == "SocialFlow"
    assert application.organizationName() == "SocialFlow"
    assert isinstance(window, MainWindow)

def test_create_application_configures_logging(
    monkeypatch,
    tmp_path,
    qtbot,
) -> None:
    """Initialize logging in the application data directory."""
    from socialflow.infrastructure.logging_config import LOG_FILENAME

    monkeypatch.setattr(
        "socialflow.main.data_directory",
        lambda: tmp_path,
    )

    window = create_application()
    qtbot.addWidget(window)

    log_file = tmp_path / "logs" / LOG_FILENAME

    assert log_file.is_file()

def test_run_shows_main_window(monkeypatch, qtbot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)

    monkeypatch.setattr(
        "socialflow.main.create_application",
        lambda: window,
    )

    exit_code = run(start_event_loop=False)

    assert window.isVisible()
    assert window.isMaximized()
    assert exit_code == 0

def test_create_application_continues_when_logging_fails(
    monkeypatch,
    qtbot,
) -> None:
    """A logging filesystem error must not prevent startup."""

    def failing_logging_configuration(_log_directory):
        raise PermissionError("Access denied to log directory")

    monkeypatch.setattr(
        "socialflow.main.configure_logging",
        failing_logging_configuration,
    )

    window = create_application()
    qtbot.addWidget(window)

    assert isinstance(window, MainWindow)

def test_create_application_propagates_main_window_failure(
    monkeypatch,
    tmp_path,
    caplog,
) -> None:
    """Main window failures propagate without duplicate logging."""

    def failing_main_window():
        raise RuntimeError("Sensitive initialization details")

    monkeypatch.setattr(
        "socialflow.main.data_directory",
        lambda: tmp_path,
    )

    monkeypatch.setattr(
        "socialflow.main.MainWindow",
        failing_main_window,
    )

    with caplog.at_level(logging.ERROR, logger="socialflow"):
        with pytest.raises(RuntimeError):
            create_application()

    assert not [
        record
        for record in caplog.records
        if record.name == "socialflow"
        and record.levelno >= logging.ERROR
    ]

def test_run_returns_nonzero_when_application_creation_fails(
    monkeypatch,
    caplog,
) -> None:
    """Application creation failure must produce a nonzero exit code."""

    def failing_create_application():
        raise RuntimeError("Sensitive startup details")

    monkeypatch.setattr(
        "socialflow.main.create_application",
        failing_create_application,
    )

    with caplog.at_level(logging.ERROR, logger="socialflow"):
        exit_code = run(start_event_loop=False)

    assert exit_code == 1
    assert "Application startup failed: RuntimeError" in caplog.text
    assert "Sensitive startup details" not in caplog.text

def test_run_logs_main_window_failure_exactly_once(
    monkeypatch,
    tmp_path,
    caplog,
) -> None:
    """Main window initialization failure produces one sanitized error."""

    def failing_main_window():
        raise RuntimeError("Sensitive initialization details")

    monkeypatch.setattr(
        "socialflow.main.data_directory",
        lambda: tmp_path,
    )

    monkeypatch.setattr(
        "socialflow.main.MainWindow",
        failing_main_window,
    )

    with caplog.at_level(logging.ERROR, logger="socialflow"):
        exit_code = run(start_event_loop=False)

    error_records = [
        record
        for record in caplog.records
        if record.name == "socialflow"
        and record.levelno >= logging.ERROR
    ]

    assert exit_code == 1
    assert len(error_records) == 1
    assert (
        error_records[0].getMessage()
        == "Application startup failed: RuntimeError"
    )
    assert "Sensitive initialization details" not in caplog.text

def test_run_returns_nonzero_when_window_show_fails(
    monkeypatch,
    caplog,
) -> None:
    """Window display failure must produce a nonzero exit code."""

    class FailingWindow:
        # noinspection PyPep8Naming
        def showMaximized(self):
            raise RuntimeError("Sensitive display details")

        def close(self):
            pass

    monkeypatch.setattr(
        "socialflow.main.create_application",
        FailingWindow,
    )

    with caplog.at_level(logging.ERROR, logger="socialflow"):
        exit_code = run(start_event_loop=False)

    assert exit_code == 1
    assert "Application startup failed: RuntimeError" in caplog.text
    assert "Sensitive display details" not in caplog.text

def test_run_closes_window_when_show_fails(
    monkeypatch,
    caplog,
) -> None:
    """Close an initialized window if displaying it fails."""

    class FailingWindow:
        def __init__(self):
            self.close_called = False

        # noinspection PyPep8Naming
        def showMaximized(self):
            raise RuntimeError("Sensitive display details")

        def close(self):
            self.close_called = True

    window = FailingWindow()

    monkeypatch.setattr(
        "socialflow.main.create_application",
        lambda: window,
    )

    with caplog.at_level(logging.ERROR, logger="socialflow"):
        exit_code = run(start_event_loop=False)

    assert exit_code == 1
    assert window.close_called
    assert "Application startup failed: RuntimeError" in caplog.text
    assert "Sensitive display details" not in caplog.text

def test_run_handles_window_cleanup_failure(
    monkeypatch,
    caplog,
) -> None:
    """Cleanup failure must not mask the original startup failure."""

    class FailingWindow:
        # noinspection PyPep8Naming
        def showMaximized(self):
            raise RuntimeError("Sensitive display details")

        def close(self):
            raise RuntimeError("Sensitive cleanup details")

    monkeypatch.setattr(
        "socialflow.main.create_application",
        FailingWindow,
    )

    with caplog.at_level(logging.WARNING, logger="socialflow"):
        exit_code = run(start_event_loop=False)

    assert exit_code == 1

    messages = [
        record.getMessage()
        for record in caplog.records
        if record.name == "socialflow"
    ]

    assert messages.count("Startup window cleanup failed.") == 1
    assert messages.count("Application startup failed: RuntimeError") == 1

    assert "Sensitive display details" not in caplog.text
    assert "Sensitive cleanup details" not in caplog.text

@pytest.mark.parametrize(
    "start_event_loop",
    (
        True,
        False,
    ),
)
def test_run_reports_corrupted_publication_history(
    monkeypatch,
    qtbot,
    caplog,
    start_event_loop: bool,
) -> None:
    assert qtbot is not None

    from PySide6.QtWidgets import QMessageBox
    from socialflow.modules.posts.repositories.json_publication_repository import (
        JsonPublicationRepository,
    )

    sensitive_details = "Sensitive publication history details"

    def fail_migration(_self):
        raise ValueError(sensitive_details)

    monkeypatch.setattr(
        JsonPublicationRepository,
        "migrate_legacy_records",
        fail_migration,
    )

    dialogs = []

    def capture_dialog(dialog_parent, dialog_title, dialog_message):
        dialogs.append(
            (dialog_parent, dialog_title, dialog_message)
        )
        return QMessageBox.StandardButton.Ok
    monkeypatch.setattr(
        QMessageBox,
        "critical",
        capture_dialog,
    )

    with caplog.at_level(logging.ERROR, logger="socialflow"):
        exit_code = run(
            start_event_loop=start_event_loop
        )

    assert exit_code == 1

    expected_message = (
        "Could not load publication history. "
        "Check the publication history file before "
        "restarting SocialFlow."
    )

    assert expected_message in caplog.text
    assert sensitive_details not in caplog.text

    if start_event_loop:
        assert len(dialogs) == 1

        parent, title, message = dialogs[0]

        assert parent is None
        assert title == "SocialFlow"
        assert message == expected_message
    else:
        assert dialogs == []

@pytest.mark.parametrize(
    "error_type",
    (
        RuntimeError,
        OSError,
    ),
)
def test_run_preserves_startup_failure_when_dialog_fails(
    monkeypatch,
    qtbot,
    caplog,
    error_type,
) -> None:
    assert qtbot is not None

    from PySide6.QtWidgets import QMessageBox

    from socialflow.modules.posts.repositories.publication_history_startup_error import (
        PublicationHistoryStartupError,
    )

    def fail_create_application():
        raise PublicationHistoryStartupError() from ValueError(
            "Sensitive publication history details"
        )

    monkeypatch.setattr(
        "socialflow.main.create_application",
        fail_create_application,
    )

    dialog_attempts = []

    def fail_dialog(parent, title, message):
        dialog_attempts.append((parent, title, message))

        raise error_type("Sensitive dialog failure details")

    monkeypatch.setattr(
        QMessageBox,
        "critical",
        fail_dialog,
    )

    with caplog.at_level(logging.WARNING, logger="socialflow"):
        exit_code = run(start_event_loop=True)

    assert exit_code == 1

    assert dialog_attempts == [
        (
            None,
            "SocialFlow",
            PublicationHistoryStartupError.MESSAGE,
        )
    ]

    messages = [
        record.getMessage()
        for record in caplog.records
        if record.name == "socialflow"
    ]

    assert messages.count(
        "Application startup failed: "
        + PublicationHistoryStartupError.MESSAGE
    ) == 1

    assert messages.count(
        "Startup error dialog failed."
    ) == 1

    assert "Sensitive publication history details" not in caplog.text
    assert "Sensitive dialog failure details" not in caplog.text

@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
@pytest.mark.parametrize("existing_directory", [False, True])
def test_create_application_secures_data_root(
    monkeypatch,
    tmp_path,
    existing_directory,
) -> None:
    directory = tmp_path / "socialflow"

    if existing_directory:
        directory.mkdir()
        directory.chmod(0o755)

    monkeypatch.setattr(
        "socialflow.main.data_directory",
        lambda: directory,
    )

    window = object()

    monkeypatch.setattr(
        "socialflow.main.MainWindow",
        lambda: window,
    )

    monkeypatch.setattr(
        "socialflow.main.configure_logging",
        lambda _directory: None,
    )

    previous_umask = os.umask(0o022)

    try:
        assert create_application() is window
    finally:
        os.umask(previous_umask)

    assert directory.is_dir()
    assert stat.S_IMODE(directory.stat().st_mode) == 0o700
    assert list(directory.iterdir()) == []


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
@pytest.mark.parametrize(
    "root_type",
    ["symlink", "dangling_symlink", "regular_file"],
)
def test_create_application_rejects_unsafe_data_root(
    monkeypatch,
    tmp_path,
    root_type,
) -> None:
    directory = tmp_path / "socialflow"
    external_directory = tmp_path / "external"

    if root_type == "symlink":
        external_directory.mkdir()
        external_directory.chmod(0o755)

        directory.symlink_to(
            external_directory,
            target_is_directory=True,
        )
    elif root_type == "dangling_symlink":
        directory.symlink_to(
            external_directory,
            target_is_directory=True,
        )
    else:
        directory.write_text(
            "Existing content",
            encoding="utf-8",
        )
        directory.chmod(0o644)

    monkeypatch.setattr(
        "socialflow.main.data_directory",
        lambda: directory,
    )

    logging_attempts = []
    window_attempts = []

    monkeypatch.setattr(
        "socialflow.main.configure_logging",
        lambda path: logging_attempts.append(path),
    )

    monkeypatch.setattr(
        "socialflow.main.MainWindow",
        lambda: window_attempts.append(True),
    )

    with pytest.raises(OSError):
        create_application()

    assert logging_attempts == []
    assert window_attempts == []

    if root_type == "symlink":
        assert directory.is_symlink()
        assert list(external_directory.iterdir()) == []
        assert stat.S_IMODE(
            external_directory.stat().st_mode
        ) == 0o755
    elif root_type == "dangling_symlink":
        assert directory.is_symlink()
        assert not external_directory.exists()
    else:
        assert directory.read_text(
            encoding="utf-8"
        ) == "Existing content"
        assert stat.S_IMODE(
            directory.stat().st_mode
        ) == 0o644