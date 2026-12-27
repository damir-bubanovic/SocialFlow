from collections.abc import Callable

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QLineEdit, QPushButton, QWidget

from socialflow.modules.posts.components.remote_category_selector import (
    RemoteCategorySelector,
)
from socialflow.modules.posts.components.remote_posts_panel import (
    RemotePostsPanel,
)

from socialflow.application.notifications.notification import NotificationSeverity
from PySide6.QtWidgets import QDialog
from PySide6.QtWidgets import QMessageBox
from socialflow.modules.accounts.models.account import Account
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.models.remote_category import RemoteCategory
from socialflow.modules.posts.services.list_remote_categories import ListRemoteCategories
from socialflow.modules.posts.controllers.remote_category_loading_controller import RemoteCategoryLoadingController
from socialflow.modules.posts.components.wordpress_category_dialog import WordPressCategoryDialog
from socialflow.modules.posts.controllers.wordpress_category_creation_controller import WordPressCategoryCreationController


class WordPressCategoryCoordinator(QObject):
    """Coordinate WordPress category retrieval and creation."""

    def __init__(
        self,
        list_remote_categories: ListRemoteCategories | None,
        wordpress_category_creation_controller:
            WordPressCategoryCreationController | None,
        selected_accounts: Callable[[], tuple[Account, ...]],
        category_selector: RemoteCategorySelector,
        add_category_button: QPushButton,
        category_name_input: QLineEdit,
        remote_posts_panel: RemotePostsPanel,
        get_loaded_remote_posts_account:
            Callable[[], Account | None],
        get_remote_post_updating_account:
            Callable[[], Account | None],
        is_remote_post_loading_shutting_down:
            Callable[[], bool],
        notify_post_operation:
            Callable[[NotificationSeverity, str, str], None],
        parent: QWidget,
    ) -> None:
        super().__init__(parent)

        self._dialog_parent = parent
        self._selected_accounts = selected_accounts
        self._category_selector = category_selector
        self._add_category_button = add_category_button
        self._category_name_input = category_name_input
        self._remote_posts_panel = remote_posts_panel
        self._get_loaded_remote_posts_account = (
            get_loaded_remote_posts_account
        )
        self._get_remote_post_updating_account = (
            get_remote_post_updating_account
        )
        self._is_remote_post_loading_shutting_down = (
            is_remote_post_loading_shutting_down
        )
        self._notify_post_operation = notify_post_operation


        self._remote_category_loading_controller = (
            RemoteCategoryLoadingController(
                list_remote_categories=list_remote_categories,
                parent=self,
            )
            if list_remote_categories is not None
            else None
        )

        self._wordpress_category_creation_controller = (
            wordpress_category_creation_controller
        )

        self._category_creation_account: Account | None = None

        self._category_creation_generation: int | None = None

        self._category_creation_shutting_down = False

        self._pending_created_category_id: int | None = None

        self._pending_category_selection_ids: tuple[int, ...] = ()

        if self._wordpress_category_creation_controller is not None:
            creation_controller = (
                self._wordpress_category_creation_controller
            )
            creation_controller.setParent(self)
            creation_controller.category_created.connect(
                self._on_wordpress_category_created
            )
            creation_controller.error_occurred.connect(
                self._on_wordpress_category_creation_error
            )
            creation_controller.finished.connect(
                self._on_wordpress_category_creation_finished
            )

        self._remote_categories_generation = 0

        self._loaded_remote_categories_account: Account | None = None

        self._remote_category_loading_generation: int | None = None

        self._remote_category_loading_account: Account | None = None

        self._pending_remote_category_account: Account | None = None

        self._remote_category_loading_shutting_down = False

        if self._remote_category_loading_controller is not None:
            controller = self._remote_category_loading_controller
            controller.categories_ready.connect(
                self._on_remote_categories_loaded
            )
            controller.error_occurred.connect(
                self._on_remote_categories_error
            )
            controller.finished.connect(
                self._on_remote_category_loading_finished
            )


    def _selected_category_wordpress_account(self) -> Account | None:
        """Return a WordPress account only when exactly one is selected."""
        accounts = tuple(
            account
            for account in self._selected_accounts()
            if account.destination == PublishingDestination.WORDPRESS
        )

        return accounts[0] if len(accounts) == 1 else None


    def sync_editing(self) -> None:
        """Enable My Posts category editing only for a validated account."""
        account = self._selected_category_wordpress_account()

        editable = (
            account is not None
            and account == self._loaded_remote_categories_account
            and account == self._get_loaded_remote_posts_account()
            and self._get_remote_post_updating_account() is None
            and not self._remote_category_loading_shutting_down
            and not self._is_remote_post_loading_shutting_down()
        )

        self._remote_posts_panel.set_remote_categories_editable(
            editable
        )


    def refresh(self) -> None:
        """Queue category loading for the selected WordPress account."""
        if self._remote_category_loading_shutting_down:
            return

        self._remote_categories_generation += 1
        self._loaded_remote_categories_account = None
        self._remote_posts_panel.set_remote_categories_editable(False)

        self._pending_created_category_id = None
        self._pending_category_selection_ids = ()

        account = self._selected_category_wordpress_account()
        self._pending_remote_category_account = account

        selector = self._category_selector
        selector.setEnabled(False)
        selector.set_selected_ids(())
        selector.set_available_categories(())

        # Prevent categories from a previous WordPress site
        # from appearing in the My Posts editor.
        self._remote_posts_panel.set_available_remote_categories(())

        self._add_category_button.setEnabled(False)

        self._start_remote_category_loading()


    def _start_remote_category_loading(self) -> None:
        """Start the latest queued request when the worker is idle."""
        controller = self._remote_category_loading_controller

        if (
            controller is None
            or self._remote_category_loading_shutting_down
            or controller.is_running
        ):
            return

        account = self._pending_remote_category_account
        self._pending_remote_category_account = None

        if account is None:
            return

        self._remote_category_loading_account = account
        self._remote_category_loading_generation = (
            self._remote_categories_generation
        )

        controller.start(account)


    def _is_current_remote_category_account(self) -> bool:
        """Reject results from an outdated WordPress account."""
        account = self._remote_category_loading_account

        if (
            account is None
            or self._remote_category_loading_shutting_down
        ):
            return False

        return (
                account == self._selected_category_wordpress_account()
                and self._pending_remote_category_account is None
                and self._remote_category_loading_generation
                == self._remote_categories_generation
        )


    def _on_remote_categories_loaded(
        self,
        categories: tuple[RemoteCategory, ...],
    ) -> None:
        """Display categories only for the current account."""
        if not self._is_current_remote_category_account():
            return

        selector = self._category_selector
        selector.set_available_categories(categories)
        selector.setEnabled(True)

        self._remote_posts_panel.set_available_remote_categories(
            categories
        )
        self._loaded_remote_categories_account = (
            self._remote_category_loading_account
        )
        self.sync_editing()

        if self._pending_created_category_id is not None:
            created_id = self._pending_created_category_id

            if any(
                    category.remote_id == created_id
                    for category in categories
            ):
                selector.set_selected_ids(
                    self._pending_category_selection_ids
                )

            self._pending_created_category_id = None
            self._pending_category_selection_ids = ()

        creation_controller = (
            self._wordpress_category_creation_controller
        )
        self._add_category_button.setEnabled(
            creation_controller is not None
            and not creation_controller.is_running
            and not self._category_creation_shutting_down
        )


    def _on_remote_categories_error(self, _message: str) -> None:
        """Keep category controls disabled after retrieval fails."""
        if not self._is_current_remote_category_account():
            return

        selector = self._category_selector
        selector.set_available_categories(())
        selector.setEnabled(False)

        self._loaded_remote_categories_account = None
        self._remote_posts_panel.set_remote_categories_editable(False)
        self._remote_posts_panel.set_available_remote_categories(())

        self._add_category_button.setEnabled(False)
        self._notify_post_operation(
            NotificationSeverity.ERROR,
            'Category retrieval failed',
            'WordPress categories could not be retrieved.',
        )


    def _on_remote_category_loading_finished(self) -> None:
        """Start any newer queued request after thread cleanup."""
        self._remote_category_loading_account = None
        self._remote_category_loading_generation = None
        self._start_remote_category_loading()


    def add_category(self) -> None:
        """Ask the user to confirm a new WordPress category."""
        controller = self._wordpress_category_creation_controller
        account = self._selected_category_wordpress_account()
        selector = self._category_selector

        if (
            controller is None
            or controller.is_running
            or self._category_creation_shutting_down
            or account is None
            or not selector.isEnabled()
        ):
            return

        generation = self._remote_categories_generation

        dialog = WordPressCategoryDialog(
            categories=selector.available_categories(),
            parent=self._dialog_parent,
            initial_name=self._category_name_input.text().strip(),
        )

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        if not dialog.is_confirmed():
            return

        # The context may have changed while the dialog was open.
        if (
            account != self._selected_category_wordpress_account()
            or not selector.isEnabled()
            or generation != self._remote_categories_generation
            or controller.is_running
            or self._category_creation_shutting_down
        ):
            return

        self._category_creation_account = account
        self._category_creation_generation = (
            self._remote_categories_generation
        )

        self._add_category_button.setEnabled(False)

        controller.start(
            account=account,
            name=dialog.category_name(),
            parent_id=dialog.parent_category_id(),
        )

        self._category_name_input.clear()


    def _is_current_category_creation(self) -> bool:
        """Check that creation still belongs to the selected account."""
        return (
                not self._category_creation_shutting_down
                and self._category_creation_account is not None
                and self._category_creation_account
                == self._selected_category_wordpress_account()
                and self._category_creation_generation
                == self._remote_categories_generation
        )


    def _on_wordpress_category_created(
        self,
        category: RemoteCategory,
    ) -> None:
        """Refresh categories and select the newly created category."""
        if not self._is_current_category_creation():
            return

        selector = self._category_selector
        selected_ids = tuple(
            dict.fromkeys(
                (*selector.selected_ids(), category.remote_id)
            )
        )

        self.refresh()

        self._pending_created_category_id = category.remote_id
        self._pending_category_selection_ids = selected_ids
        self._notify_post_operation(
            NotificationSeverity.SUCCESS,
            'Category created',
            'The WordPress category was created successfully.',
        )


    def _on_wordpress_category_creation_error(
        self,
        _message: str,
    ) -> None:
        """Report failures only for the current WordPress account."""
        if not self._is_current_category_creation():
            return

        QMessageBox.warning(
            self._dialog_parent,
            "WordPress category creation failed",
            "The WordPress category could not be created.",
        )
        self._notify_post_operation(
            NotificationSeverity.ERROR,
            'Category creation failed',
            'The WordPress category could not be created.',
        )


    def _on_wordpress_category_creation_finished(self) -> None:
        """Clear creation state after background thread cleanup."""
        account = self._category_creation_account
        self._category_creation_account = None
        self._category_creation_generation = None

        if self._category_creation_shutting_down:
            return

        if account != self._selected_category_wordpress_account():
            return

        # Re-enable only when the category list is available.
        loading = self._remote_category_loading_controller
        if (
            loading is not None
            and not loading.is_running
            and self._category_selector.isEnabled()
        ):
            self._add_category_button.setEnabled(True)


    def prepare_shutdown(self) -> None:
        """Prevent category requests and discard pending work."""
        self._category_creation_shutting_down = True
        self._pending_created_category_id = None
        self._remote_category_loading_shutting_down = True
        self._pending_remote_category_account = None

    def shutdown(self) -> None:
        """Stop category retrieval and creation safely."""
        self.prepare_shutdown()

        if self._remote_category_loading_controller is not None:
            self._remote_category_loading_controller.shutdown()

        if self._wordpress_category_creation_controller is not None:
            self._wordpress_category_creation_controller.shutdown()
