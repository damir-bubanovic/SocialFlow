import logging

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from socialflow.modules.posts.services.list_recent_publications import (
    ListRecentPublications,
)
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.publication import Publication
from socialflow.modules.posts.components.recent_posts_list import RecentPostsList


logger = logging.getLogger(__name__)


class RecentPostsPanel(QWidget):
    """Display recent publication history for an account."""

    publication_selected = Signal(Publication)

    def __init__(
        self,
        list_recent_publications: ListRecentPublications,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self._list_recent_publications = list_recent_publications
        self._account: Account | None = None

        self.title = QLabel("Recent posts", self)
        self.recent_posts_list = RecentPostsList(self)
        self.missing_images_warning = QLabel(self)
        self.missing_images_warning.setWordWrap(True)
        self.missing_images_warning.setStyleSheet("color: #b45309;")
        self.missing_images_warning.hide()

        self.history_error_label = QLabel(self)
        self.history_error_label.setWordWrap(True)
        self.history_error_label.setStyleSheet("color: #b91c1c;")
        self.history_error_label.hide()

        layout = QVBoxLayout()
        layout.addWidget(self.title)
        layout.addWidget(self.recent_posts_list)
        layout.addWidget(self.history_error_label)
        layout.addWidget(self.missing_images_warning)

        self.setLayout(layout)

        self.recent_posts_list.itemSelectionChanged.connect(
            self._emit_selected_publication
        )

    def set_account(
        self,
        account: Account | None,
    ) -> None:
        """Display recent publications for an account."""
        self._account = account
        self.refresh()

    def refresh(self) -> None:
        """Refresh publication history for the current account."""
        self.missing_images_warning.clear()
        self.missing_images_warning.hide()

        self.history_error_label.clear()
        self.history_error_label.hide()

        if self._account is None:
            self.recent_posts_list.set_publications(())
            return

        try:
            publications = self._list_recent_publications.execute(
                self._account
            )
        except (ValueError, OSError) as error:
            logger.warning(
                "Could not load publication history: %s",
                type(error).__name__,
            )

            self.recent_posts_list.set_publications(())

            self.history_error_label.setText(
                "Publication history is unavailable."
            )
            self.history_error_label.show()

            return

        self.recent_posts_list.set_publications(publications)

    def _emit_selected_publication(self) -> None:
        """Emit the selected publication and update image warnings."""
        publication = self.recent_posts_list.selected_publication()

        self.missing_images_warning.clear()
        self.missing_images_warning.hide()

        if publication is None:
            return

        try:
            missing_images = (
                self._list_recent_publications.missing_images_for_publication(
                    publication.id
                )
            )
        except (ValueError, OSError) as error:
            logger.warning(
                "Could not inspect publication history images: %s",
                type(error).__name__,
            )

            self.recent_posts_list.set_publications(())

            self.history_error_label.setText(
                "Publication history is unavailable."
            )
            self.history_error_label.show()

            return

        if missing_images:
            count = len(missing_images)
            image_word = "image" if count == 1 else "images"

            self.missing_images_warning.setText(
                f"Warning: {count} missing {image_word} "
                "for this publication."
            )
            self.missing_images_warning.show()

        self.publication_selected.emit(publication)
