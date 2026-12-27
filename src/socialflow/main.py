import sys
import logging
from PySide6.QtWidgets import QApplication, QMessageBox

from socialflow.modules.posts.repositories.publication_history_startup_error import (
    PublicationHistoryStartupError,
)

from socialflow.infrastructure.logging_config import (
    configure_fallback_logging,
    configure_logging,
)
from socialflow.infrastructure.storage.data_directory import data_directory
from socialflow.infrastructure.storage.private_storage import (
    ensure_private_directory,
)
from socialflow.ui.main_window import MainWindow
from socialflow.constants import APP_NAME, APP_ORGANIZATION


def create_application() -> MainWindow:
    """Create the main SocialFlow application window."""
    application = QApplication.instance()

    if application is None:
        application = QApplication(sys.argv)

    application.setApplicationName(APP_NAME)
    application.setOrganizationName(APP_ORGANIZATION)

    storage_directory = data_directory()
    ensure_private_directory(storage_directory)

    try:
        configure_logging(storage_directory / "logs")
    except OSError:
        configure_fallback_logging()
        logging.getLogger("socialflow").warning(
            "Persistent logging is unavailable."
        )

    return MainWindow()

def run(*, start_event_loop: bool = True) -> int:
    """Start the SocialFlow desktop application."""
    window = None

    try:
        window = create_application()
        window.showMaximized()
    except Exception as error:
        if window is not None:
            try:
                window.close()
            except (RuntimeError, OSError):
                logging.getLogger("socialflow").warning(
                    "Startup window cleanup failed."
                )
        if isinstance(error, PublicationHistoryStartupError):
            message = PublicationHistoryStartupError.MESSAGE

            logging.getLogger("socialflow").error(
                "Application startup failed: %s",
                message,
            )

            if (
                start_event_loop
                and QApplication.instance() is not None
            ):
                try:
                    QMessageBox.critical(
                        None,
                        APP_NAME,
                        message,
                    )
                except (RuntimeError, OSError):
                    logging.getLogger("socialflow").warning(
                        "Startup error dialog failed."
                    )
        else:
            logging.getLogger("socialflow").error(
                "Application startup failed: %s",
                type(error).__name__,
            )

        return 1

    if not start_event_loop:
        return 0

    application = QApplication.instance()

    if application is None:
        return 1

    return application.exec()