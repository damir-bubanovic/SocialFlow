"""WordPress category workflow tests for PostsPage."""

from typing import Any
from unittest.mock import Mock

import pytest

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.modules.posts.controllers.remote_post_editing_coordinator import (
    RemotePostEditingCoordinator,
)
from socialflow.modules.posts.controllers.remote_posts_coordinator import (
    RemotePostsCoordinator,
)
from socialflow.modules.posts.controllers.wordpress_category_coordinator import (
    WordPressCategoryCoordinator,
)
from socialflow.modules.posts.views.posts_page import PostsPage


def test_category_loading_rejects_outdated_generation():
    """A response for an earlier selection must not be accepted."""
    from unittest.mock import Mock


    # Use a mock rather than initializing the full QWidget.
    # Test the guard with an unbound method and mocked attributes.
    mock_page = Mock()
    mock_page._remote_category_loading_account = Mock()
    mock_page._remote_category_loading_shutting_down = False
    mock_page._pending_remote_category_account = None
    mock_page._remote_category_loading_generation = 1
    mock_page._remote_categories_generation = 2
    mock_page._selected_category_wordpress_account.return_value = (
        mock_page._remote_category_loading_account
    )

    assert (
        WordPressCategoryCoordinator._is_current_remote_category_account(mock_page)
        is False
    )




def test_category_creation_rejects_old_account():
    from unittest.mock import Mock

    page = Mock()
    page._category_creation_shutting_down = False
    page._category_creation_account = "account-a"
    page._category_creation_generation = 2
    page._remote_categories_generation = 2
    page._selected_category_wordpress_account.return_value = "account-b"

    assert (
        WordPressCategoryCoordinator._is_current_category_creation(page)
        is False
    )


def test_category_creation_rejects_old_generation():
    from unittest.mock import Mock

    page = Mock()
    page._category_creation_shutting_down = False
    page._category_creation_account = "account-a"
    page._category_creation_generation = 1
    page._remote_categories_generation = 2
    page._selected_category_wordpress_account.return_value = "account-a"

    assert (
        WordPressCategoryCoordinator._is_current_category_creation(page)
        is False
    )


def test_category_creation_accepts_current_account():
    from unittest.mock import Mock

    page = Mock()
    page._category_creation_shutting_down = False
    page._category_creation_account = "account-a"
    page._category_creation_generation = 2
    page._remote_categories_generation = 2
    page._selected_category_wordpress_account.return_value = "account-a"

    assert (
        WordPressCategoryCoordinator._is_current_category_creation(page)
        is True
    )


def test_category_creation_rejects_shutdown():
    from unittest.mock import Mock

    page = Mock()
    page._category_creation_shutting_down = True
    page._category_creation_account = "account-a"
    page._category_creation_generation = 2
    page._remote_categories_generation = 2
    page._selected_category_wordpress_account.return_value = "account-a"

    assert (
        WordPressCategoryCoordinator._is_current_category_creation(page)
        is False
    )



def test_created_category_preserves_existing_selections():
    from unittest.mock import Mock

    from socialflow.modules.posts.models.remote_category import RemoteCategory

    page = Mock()
    selector = Mock()
    selector.selected_ids.return_value = (10, 20)

    page._category_selector = selector

    def refresh():
        selector.set_selected_ids(())
        page._pending_created_category_id = None
        page._pending_category_selection_ids = ()

    page.refresh.side_effect = refresh
    page._is_current_category_creation.return_value = True

    WordPressCategoryCoordinator._on_wordpress_category_created(
        page,
        RemoteCategory(30, "New category"),
    )

    assert page._pending_created_category_id == 30
    assert page._pending_category_selection_ids == (10, 20, 30)


def test_created_category_selection_does_not_duplicate_ids():
    from unittest.mock import Mock

    from socialflow.modules.posts.models.remote_category import RemoteCategory

    page = Mock()
    page._is_current_category_creation.return_value = True
    page._category_selector.selected_ids.return_value = (
        10, 30
    )

    WordPressCategoryCoordinator._on_wordpress_category_created(
        page,
        RemoteCategory(30, "Existing selection"),
    )

    assert page._pending_category_selection_ids == (10, 30)


def test_outdated_creation_does_not_refresh_categories():
    from unittest.mock import Mock

    from socialflow.modules.posts.models.remote_category import RemoteCategory

    page = Mock()
    page._is_current_category_creation.return_value = False

    WordPressCategoryCoordinator._on_wordpress_category_created(
        page,
        RemoteCategory(30, "Outdated category"),
    )

    page.refresh.assert_not_called()



def test_add_category_cancel_does_not_create(qtbot, monkeypatch):
    from unittest.mock import Mock
    from PySide6.QtWidgets import QDialog
    from socialflow.modules.posts.models.remote_category import RemoteCategory
    from socialflow.modules.posts.components.remote_category_selector import (
        RemoteCategorySelector,
    )

    selector = RemoteCategorySelector()
    qtbot.addWidget(selector)
    selector.set_available_categories(
        (RemoteCategory(10, "Technology"),)
    )

    controller = Mock()
    controller.is_running = False

    page = Mock()
    page._wordpress_category_creation_controller = controller
    page._selected_category_wordpress_account.return_value = "account-a"
    page._category_creation_shutting_down = False
    page._remote_categories_generation = 5
    page._category_selector = selector

    page._category_name_input = Mock()
    page._category_name_input.text.return_value = "  Python  "

    class CancelledDialog:
        def __init__(self, categories, parent, initial_name):
            assert len(categories) == 1
            assert initial_name == "Python"
            _ = parent

        @staticmethod
        def exec():
            return QDialog.DialogCode.Rejected

    monkeypatch.setattr(
        "socialflow.modules.posts.controllers.wordpress_category_coordinator.WordPressCategoryDialog",
        CancelledDialog,
    )

    WordPressCategoryCoordinator.add_category(page)

    controller.start.assert_not_called()
    page._category_name_input.clear.assert_not_called()


def test_add_category_submits_name_and_parent(qtbot, monkeypatch):
    from unittest.mock import Mock
    from PySide6.QtWidgets import QDialog, QPushButton
    from socialflow.modules.posts.models.remote_category import RemoteCategory
    from socialflow.modules.posts.components.remote_category_selector import (
        RemoteCategorySelector,
    )

    selector = RemoteCategorySelector()
    qtbot.addWidget(selector)
    selector.set_available_categories(
        (RemoteCategory(10, "Technology"),)
    )

    controller = Mock()
    controller.is_running = False

    button = QPushButton()
    qtbot.addWidget(button)

    page = Mock()
    page._wordpress_category_creation_controller = controller
    page._selected_category_wordpress_account.return_value = "account-a"
    page._category_creation_shutting_down = False
    page._remote_categories_generation = 5
    page._category_selector = selector
    page._add_category_button = button

    page._category_name_input = Mock()
    page._category_name_input.text.return_value = "  Python  "

    class ConfirmedDialog:
        def __init__(self, categories, parent, initial_name):
            assert categories[0].remote_id == 10
            assert initial_name == "Python"
            _ = parent

        @staticmethod
        def exec():
            return QDialog.DialogCode.Accepted

        @staticmethod
        def is_confirmed():
            return True

        @staticmethod
        def category_name():
            return "Python"

        @staticmethod
        def parent_category_id():
            return 10

    monkeypatch.setattr(
        "socialflow.modules.posts.controllers.wordpress_category_coordinator.WordPressCategoryDialog",
        ConfirmedDialog,
    )

    WordPressCategoryCoordinator.add_category(page)

    controller.start.assert_called_once_with(
        account="account-a",
        name="Python",
        parent_id=10,
    )
    assert page._category_creation_generation == 5
    assert button.isEnabled() is False
    page._category_name_input.clear.assert_called_once_with()


def test_category_creation_error_preserves_selection(qtbot, monkeypatch):
    from unittest.mock import Mock
    from PySide6.QtWidgets import QMessageBox
    from socialflow.modules.posts.models.remote_category import RemoteCategory
    from socialflow.modules.posts.components.remote_category_selector import (
        RemoteCategorySelector,
    )

    selector = RemoteCategorySelector()
    qtbot.addWidget(selector)
    selector.set_available_categories(
        (
            RemoteCategory(10, "Technology"),
            RemoteCategory(20, "Python", parent_id=10),
        )
    )
    selector.set_selected_ids((10, 20))

    page = Mock()
    page._category_selector = selector
    page._is_current_category_creation.return_value = True

    warnings = []

    monkeypatch.setattr(
        QMessageBox,
        "warning",
        lambda *args: warnings.append(args),
    )

    WordPressCategoryCoordinator._on_wordpress_category_creation_error(
        page,
        "Authentication failed",
    )

    assert len(warnings) == 1
    assert warnings[0][2] == "The WordPress category could not be created."
    assert selector.selected_ids() == (10, 20)

    page._notify_post_operation.assert_called_once_with(
        NotificationSeverity.ERROR,
        'Category creation failed',
        'The WordPress category could not be created.',
    )


def test_category_creation_old_account_result_is_ignored(qtbot):
    from unittest.mock import Mock
    from socialflow.modules.posts.models.remote_category import RemoteCategory
    from socialflow.modules.posts.components.remote_category_selector import (
        RemoteCategorySelector,
    )

    selector = RemoteCategorySelector()
    qtbot.addWidget(selector)
    selector.set_available_categories(
        (RemoteCategory(10, "Technology"),)
    )
    selector.set_selected_ids((10,))

    page = Mock()
    page._category_selector = selector
    page._category_creation_shutting_down = False
    page._category_creation_account = "account-a"
    page._category_creation_generation = 3
    page._remote_categories_generation = 4
    page._selected_category_wordpress_account.return_value = "account-b"

    page._is_current_category_creation.side_effect = (
        lambda: WordPressCategoryCoordinator._is_current_category_creation(page)
    )

    WordPressCategoryCoordinator._on_wordpress_category_created(
        page,
        RemoteCategory(30, "New category"),
    )

    assert selector.selected_ids() == (10,)
    page.refresh.assert_not_called()

    page._notify_post_operation.assert_not_called()



def test_category_refresh_restores_existing_and_created_ids(qtbot):
    from unittest.mock import Mock

    from PySide6.QtWidgets import QPushButton

    from socialflow.modules.posts.models.remote_category import RemoteCategory
    from socialflow.modules.posts.components.remote_category_selector import (
        RemoteCategorySelector,
    )

    selector = RemoteCategorySelector()
    qtbot.addWidget(selector)

    button = QPushButton()
    qtbot.addWidget(button)

    page = Mock()
    page._category_selector = selector
    page._add_category_button = button

    page._is_current_remote_category_account.return_value = True
    page._pending_created_category_id = 30
    page._pending_category_selection_ids = (10, 20, 30)
    page._category_creation_shutting_down = False

    controller = Mock()
    controller.is_running = False
    page._wordpress_category_creation_controller = controller

    categories = (
        RemoteCategory(10, "Technology"),
        RemoteCategory(20, "Python", parent_id=10),
        RemoteCategory(30, "Django", parent_id=20),
    )

    WordPressCategoryCoordinator._on_remote_categories_loaded(page, categories)

    assert selector.selected_ids() == (10, 20, 30)
    assert selector.isEnabled()
    assert button.isEnabled()
    assert page._pending_created_category_id is None
    assert page._pending_category_selection_ids == ()


def test_category_refresh_selects_created_category_only(qtbot):
    from unittest.mock import Mock

    from PySide6.QtWidgets import QPushButton

    from socialflow.modules.posts.models.remote_category import RemoteCategory
    from socialflow.modules.posts.components.remote_category_selector import (
        RemoteCategorySelector,
    )

    selector = RemoteCategorySelector()
    qtbot.addWidget(selector)

    button = QPushButton()
    qtbot.addWidget(button)

    page = Mock()
    page._category_selector = selector
    page._add_category_button = button

    page._is_current_remote_category_account.return_value = True
    page._pending_created_category_id = 30
    page._pending_category_selection_ids = (30,)
    page._category_creation_shutting_down = False

    controller = Mock()
    controller.is_running = False
    page._wordpress_category_creation_controller = controller

    WordPressCategoryCoordinator._on_remote_categories_loaded(
        page,
        (
            RemoteCategory(10, "Technology"),
            RemoteCategory(30, "Django", parent_id=10),
        ),
    )

    assert selector.selected_ids() == (30,)
    assert page._pending_created_category_id is None


def test_category_refresh_missing_created_category(qtbot):
    from unittest.mock import Mock

    from PySide6.QtWidgets import QPushButton

    from socialflow.modules.posts.models.remote_category import RemoteCategory
    from socialflow.modules.posts.components.remote_category_selector import (
        RemoteCategorySelector,
    )

    selector = RemoteCategorySelector()
    qtbot.addWidget(selector)

    button = QPushButton()
    qtbot.addWidget(button)

    page = Mock()
    page._category_selector = selector
    page._add_category_button = button

    page._is_current_remote_category_account.return_value = True
    page._pending_created_category_id = 30
    page._pending_category_selection_ids = (10, 30)
    page._category_creation_shutting_down = False

    controller = Mock()
    controller.is_running = False
    page._wordpress_category_creation_controller = controller

    WordPressCategoryCoordinator._on_remote_categories_loaded(
        page,
        (RemoteCategory(10, "Technology"),),
    )

    assert selector.selected_ids() == ()
    assert page._pending_created_category_id is None
    assert page._pending_category_selection_ids == ()


def test_category_refresh_ignores_old_account_result(qtbot):
    from unittest.mock import Mock

    from PySide6.QtWidgets import QPushButton

    from socialflow.modules.posts.models.remote_category import RemoteCategory
    from socialflow.modules.posts.components.remote_category_selector import (
        RemoteCategorySelector,
    )

    selector = RemoteCategorySelector()
    qtbot.addWidget(selector)

    selector.set_available_categories(
        (RemoteCategory(50, "Current account category"),)
    )
    selector.set_selected_ids((50,))

    button = QPushButton()
    qtbot.addWidget(button)
    button.setEnabled(False)

    page = Mock()
    page._category_selector = selector
    page._add_category_button = button

    page._is_current_remote_category_account.return_value = False
    page._pending_created_category_id = None
    page._pending_category_selection_ids = ()

    WordPressCategoryCoordinator._on_remote_categories_loaded(
        page,
        (RemoteCategory(10, "Old account category"),),
    )

    assert selector.selected_ids() == (50,)
    assert tuple(
        category.remote_id
        for category in selector.available_categories()
    ) == (50,)
    assert button.isEnabled() is False




def test_category_specific_account_selection_rejects_multiple_wordpress_accounts():
    from unittest.mock import Mock

    from socialflow.modules.accounts.models.account import Account
    from socialflow.core.destination import (
        PublishingDestination,
    )

    first = Account(
        name="WordPress A",
        destination=PublishingDestination.WORDPRESS,
    )
    second = Account(
        name="WordPress B",
        destination=PublishingDestination.WORDPRESS,
    )

    page = Mock()
    page._selected_accounts.return_value = (first, second)

    assert WordPressCategoryCoordinator._selected_category_wordpress_account(page) is None


def test_category_loading_rejects_result_after_multiple_accounts_selected():
    from unittest.mock import Mock

    from socialflow.modules.accounts.models.account import Account
    from socialflow.core.destination import (
        PublishingDestination,
    )

    first = Account(
        name="WordPress A",
        destination=PublishingDestination.WORDPRESS,
    )
    second = Account(
        name="WordPress B",
        destination=PublishingDestination.WORDPRESS,
    )

    page = Mock()
    page._selected_accounts.return_value = (first, second)
    page._selected_category_wordpress_account = lambda: (
        WordPressCategoryCoordinator._selected_category_wordpress_account(page)
    )

    page._remote_category_loading_account = first
    page._remote_category_loading_shutting_down = False
    page._pending_remote_category_account = None
    page._remote_category_loading_generation = 5
    page._remote_categories_generation = 5

    assert (
        WordPressCategoryCoordinator._is_current_remote_category_account(page)
        is False
    )


def test_category_creation_rejects_result_after_multiple_accounts_selected():
    from unittest.mock import Mock

    from socialflow.modules.accounts.models.account import Account
    from socialflow.core.destination import (
        PublishingDestination,
    )

    first = Account(
        name="WordPress A",
        destination=PublishingDestination.WORDPRESS,
    )
    second = Account(
        name="WordPress B",
        destination=PublishingDestination.WORDPRESS,
    )

    page = Mock()
    page._selected_accounts.return_value = (first, second)
    page._selected_category_wordpress_account = lambda: (
        WordPressCategoryCoordinator._selected_category_wordpress_account(page)
    )

    page._category_creation_shutting_down = False
    page._category_creation_account = first
    page._category_creation_generation = 5
    page._remote_categories_generation = 5

    assert WordPressCategoryCoordinator._is_current_category_creation(page) is False



def test_shared_wordpress_account_selection_preserves_first_account():
    from unittest.mock import Mock

    from socialflow.modules.accounts.models.account import Account
    from socialflow.core.destination import (
        PublishingDestination,
    )

    first = Account(
        name="WordPress A",
        destination=PublishingDestination.WORDPRESS,
    )
    second = Account(
        name="WordPress B",
        destination=PublishingDestination.WORDPRESS,
    )

    page = Mock()
    page._selected_accounts.return_value = (first, second)

    page.post_editor.selected_accounts.return_value = (
        page._selected_accounts.return_value
    )

    assert PostsPage._selected_wordpress_account(page) == first
    assert WordPressCategoryCoordinator._selected_category_wordpress_account(page) is None




def test_category_load_updates_my_posts_without_changing_selection(
    qtbot,
):
    from PySide6.QtWidgets import QPushButton
    from socialflow.modules.posts.models.remote_category import RemoteCategory
    from socialflow.modules.posts.components.remote_category_selector import (
        RemoteCategorySelector,
    )

    create_selector = RemoteCategorySelector()
    my_posts_selector = RemoteCategorySelector()
    button = QPushButton()

    for widget in (create_selector, my_posts_selector, button):
        qtbot.addWidget(widget)

    my_posts_selector.set_selected_ids((10, 20))

    page = Mock()
    page._category_selector = create_selector
    page._add_category_button = button
    page._is_current_remote_category_account.return_value = True
    page._pending_created_category_id = None
    page._category_creation_shutting_down = False
    page._wordpress_category_creation_controller.is_running = False

    categories = (
        RemoteCategory(10, "Technology"),
        RemoteCategory(20, "Python", parent_id=10),
    )

    page._remote_posts_panel.set_available_remote_categories.side_effect = (
        my_posts_selector.set_available_categories
    )

    WordPressCategoryCoordinator._on_remote_categories_loaded(page, categories)

    assert create_selector.available_categories() == categories
    assert my_posts_selector.available_categories() == categories
    assert my_posts_selector.selected_ids() == (10, 20)


def test_category_load_error_clears_my_posts_names(qtbot):
    from socialflow.modules.posts.models.remote_category import RemoteCategory
    from socialflow.modules.posts.components.remote_category_selector import (
        RemoteCategorySelector,
    )

    create_selector = RemoteCategorySelector()
    my_posts_selector = RemoteCategorySelector()

    qtbot.addWidget(create_selector)
    qtbot.addWidget(my_posts_selector)

    categories = (RemoteCategory(10, "Technology"),)

    create_selector.set_available_categories(categories)
    my_posts_selector.set_available_categories(categories)
    my_posts_selector.set_selected_ids((10,))

    page = Mock()
    page._category_selector = create_selector
    page._is_current_remote_category_account.return_value = True

    page._remote_posts_panel.set_available_remote_categories.side_effect = (
        my_posts_selector.set_available_categories
    )

    WordPressCategoryCoordinator._on_remote_categories_error(
        page,
        "WordPress request failed",
    )

    assert create_selector.available_categories() == ()
    assert my_posts_selector.available_categories() == ()
    assert my_posts_selector.selected_ids() == (10,)




@pytest.mark.parametrize(
    "categories",
    [(10, 20), ()],
)
def test_category_save_handler_forwards_changes(categories):
    page = Mock()

    editing = page._remote_editing
    editing._remote_posts = page._remote_posts
    editing._remote_posts_panel = page.remote_posts_panel
    editing._selected_accounts = (
        lambda: page.post_editor.selected_accounts()
    )
    editing._is_trashing = (
        lambda: page._remote_lifecycle.is_trashing
    )
    editing._is_restoring = (
        lambda: page._remote_lifecycle.is_restoring
    )
    editing._sync_category_editing = (
        page._wordpress_categories.sync_editing
    )
    editing._notify = page._notify_post_operation

    RemotePostEditingCoordinator.save_with_categories(
        page._remote_editing,
        "123",
        "Updated content",
        None,
        None,
        None,
        None,
        None,
        categories,
    )

    page._remote_editing.save.assert_called_once_with(
        "123",
        "Updated content",
        tags=None,
        featured_media_id=None,
        status=None,
        excerpt=None,
        title=None,
        categories=categories,
    )


@pytest.mark.parametrize(
    "categories",
    [(0,), (-1,), (True,), ("10",), [10], "10"],
)
def test_category_save_handler_rejects_invalid_ids(
    categories: Any,
):
    page = Mock()

    editing = page._remote_editing
    editing._remote_posts = page._remote_posts
    editing._remote_posts_panel = page.remote_posts_panel
    editing._selected_accounts = (
        lambda: page.post_editor.selected_accounts()
    )
    editing._is_trashing = (
        lambda: page._remote_lifecycle.is_trashing
    )
    editing._is_restoring = (
        lambda: page._remote_lifecycle.is_restoring
    )
    editing._sync_category_editing = (
        page._wordpress_categories.sync_editing
    )
    editing._notify = page._notify_post_operation

    RemotePostEditingCoordinator.save_with_categories(
        page._remote_editing,
        "123",
        "Updated content",
        None,
        None,
        None,
        None,
        None,
        categories,
    )

    page._remote_editing.save.assert_not_called()
    page.remote_posts_panel.restore_editing.assert_called_once_with()
    page.remote_posts_panel.status_label.setText.assert_called_once_with(
        "WordPress category IDs must be positive integers."
    )




@pytest.mark.parametrize(
    (
        "categories_loaded",
        "posts_loaded",
        "same_account",
        "expected_editable",
    ),
    [
        (True, True, True, True),
        (True, False, True, False),
        (False, True, True, False),
        (False, False, True, False),
        (True, True, False, False),
    ],
    ids=[
        "both-loaded",
        "categories-before-posts",
        "posts-before-categories",
        "neither-loaded",
        "different-wordpress-accounts",
    ],
)
def test_my_posts_category_editing_requires_matching_loaded_accounts(
    categories_loaded,
    posts_loaded,
    same_account,
    expected_editable,
):
    from unittest.mock import Mock

    page = Mock()
    account_a = object()
    account_b = object()

    page._selected_category_wordpress_account.return_value = account_a
    page._loaded_remote_categories_account = (
        account_a if categories_loaded else None
    )
    page._get_loaded_remote_posts_account.return_value = (
        (account_a if same_account else account_b)
        if posts_loaded
        else None
    )
    page._get_remote_post_updating_account.return_value = None
    page._remote_category_loading_shutting_down = False
    page._is_remote_post_loading_shutting_down.return_value = False

    WordPressCategoryCoordinator.sync_editing(page)

    page._remote_posts_panel.set_remote_categories_editable.assert_called_once_with(
        expected_editable
    )


def test_empty_wordpress_category_catalog_counts_as_loaded():
    from unittest.mock import Mock

    page = Mock()
    account = object()

    page._is_current_remote_category_account.return_value = True
    page._remote_category_loading_account = account
    page._loaded_remote_categories_account = None
    page._pending_created_category_id = None
    page._wordpress_category_creation_controller = None

    WordPressCategoryCoordinator._on_remote_categories_loaded(page, ())

    page._category_selector.set_available_categories.assert_called_once_with(
        ()
    )
    page._remote_posts_panel.set_available_remote_categories.assert_called_once_with(
        ()
    )
    assert page._loaded_remote_categories_account is account
    page.sync_editing.assert_called_once_with()


def test_wordpress_category_loading_failure_revokes_editing():
    from unittest.mock import Mock

    page = Mock()
    page._is_current_remote_category_account.return_value = True
    page._loaded_remote_categories_account = object()

    WordPressCategoryCoordinator._on_remote_categories_error(
        page,
        "WordPress request failed",
    )

    assert page._loaded_remote_categories_account is None
    page._remote_posts_panel.set_remote_categories_editable.assert_called_once_with(
        False
    )
    page._remote_posts_panel.set_available_remote_categories.assert_called_once_with(
        ()
    )
    page._category_selector.setEnabled.assert_called_once_with(
        False
    )

    page._notify_post_operation.assert_called_once_with(
        NotificationSeverity.ERROR,
        'Category retrieval failed',
        'WordPress categories could not be retrieved.',
    )


def test_stale_wordpress_category_result_is_ignored():
    from unittest.mock import Mock

    page = Mock()
    page._is_current_remote_category_account.return_value = False
    page._loaded_remote_categories_account = None

    WordPressCategoryCoordinator._on_remote_categories_loaded(page, ())

    assert page._loaded_remote_categories_account is None
    page._remote_posts_panel.set_available_remote_categories.assert_not_called()
    page.sync_editing.assert_not_called()


def test_wordpress_category_editing_stays_disabled_during_shutdown():
    from unittest.mock import Mock

    page = Mock()
    account = object()

    page._selected_category_wordpress_account.return_value = account
    page._loaded_remote_categories_account = account
    page._get_loaded_remote_posts_account.return_value = account
    page._get_remote_post_updating_account.return_value = None
    page._remote_category_loading_shutting_down = True
    page._is_remote_post_loading_shutting_down.return_value = False

    WordPressCategoryCoordinator.sync_editing(page)

    page._remote_posts_panel.set_remote_categories_editable.assert_called_once_with(
        False
    )




def test_remote_post_loading_error_revokes_category_editing():
    from unittest.mock import Mock

    page = Mock()
    page._is_current_remote_post_account.return_value = True
    page._loaded_remote_posts = (object(),)
    page._loaded_remote_posts_account = object()
    page._remote_posts_error = None

    RemotePostsCoordinator._on_remote_posts_error(
        page, "WordPress connection failed"
    )

    assert page._loaded_remote_posts == ()
    assert page._loaded_remote_posts_account is None
    assert page._remote_posts_error == "WordPress posts could not be retrieved."
    page._remote_posts_panel.set_remote_categories_editable.assert_called_once_with(
        False
    )
    page._remote_posts_panel.show_error.assert_called_once_with(
        'WordPress posts could not be retrieved.'
    )


def test_stale_post_loading_error_does_not_clear_new_account():
    from unittest.mock import Mock

    page = Mock()
    page._is_current_remote_post_account.return_value = False
    account = object()
    posts = (object(),)
    page._loaded_remote_posts_account = account
    page._loaded_remote_posts = posts

    RemotePostsCoordinator._on_remote_posts_error(
        page, "Old account request failed"
    )

    assert page._loaded_remote_posts_account is account
    assert page._loaded_remote_posts is posts
    page._remote_posts_panel.show_error.assert_not_called()
    page._remote_posts_panel.set_remote_categories_editable.assert_not_called()


def test_failed_post_update_resynchronizes_category_editing():
    from unittest.mock import Mock

    page = Mock()
    account = object()

    page._remote_editing._remote_post_updating_shutting_down = False
    page._remote_editing._remote_post_updating_account = account
    page._remote_editing._remote_post_updating_generation = 4
    page._remote_posts.generation = 4
    page._remote_posts.loaded_account = account
    page._remote_editing._remote_post_update_succeeded = False

    editing = page._remote_editing
    editing._remote_posts = page._remote_posts
    editing._remote_posts_panel = page.remote_posts_panel
    editing._selected_accounts = (
        lambda: page.post_editor.selected_accounts()
    )
    editing._is_trashing = (
        lambda: page._remote_lifecycle.is_trashing
    )
    editing._is_restoring = (
        lambda: page._remote_lifecycle.is_restoring
    )
    editing._sync_category_editing = (
        page._wordpress_categories.sync_editing
    )
    editing._notify = page._notify_post_operation

    RemotePostEditingCoordinator._on_remote_post_update_finished(page._remote_editing)

    page._wordpress_categories.sync_editing.assert_called_once_with()
    page.remote_posts_panel.restore_editing.assert_called_once_with()
    page._remote_posts.refresh.assert_not_called()


def test_stale_post_update_does_not_restore_category_editing():
    from unittest.mock import Mock

    page = Mock()

    page._remote_editing._remote_post_updating_shutting_down = False
    page._remote_editing._remote_post_updating_account = object()
    page._remote_editing._remote_post_updating_generation = 3
    page._remote_posts.generation = 4
    page._remote_posts.loaded_account = object()
    page._remote_editing._remote_post_update_succeeded = False

    editing = page._remote_editing
    editing._remote_posts = page._remote_posts
    editing._remote_posts_panel = page.remote_posts_panel
    editing._selected_accounts = (
        lambda: page.post_editor.selected_accounts()
    )
    editing._is_trashing = (
        lambda: page._remote_lifecycle.is_trashing
    )
    editing._is_restoring = (
        lambda: page._remote_lifecycle.is_restoring
    )
    editing._sync_category_editing = (
        page._wordpress_categories.sync_editing
    )
    editing._notify = page._notify_post_operation

    RemotePostEditingCoordinator._on_remote_post_update_finished(page._remote_editing)

    page._wordpress_categories.sync_editing.assert_not_called()
    page.remote_posts_panel.restore_editing.assert_not_called()
    page._remote_posts.refresh.assert_not_called()


def test_category_refresh_during_save_keeps_editing_disabled():
    from unittest.mock import Mock

    page = Mock()
    account = object()

    page._selected_category_wordpress_account.return_value = account
    page._loaded_remote_categories_account = account
    page._get_loaded_remote_posts_account.return_value = account
    page._get_remote_post_updating_account.return_value = account
    page._remote_category_loading_shutting_down = False
    page._is_remote_post_loading_shutting_down.return_value = False

    WordPressCategoryCoordinator.sync_editing(page)

    page._remote_posts_panel.set_remote_categories_editable.assert_called_once_with(
        False
    )


def test_category_creation_emits_success_notification():
    from socialflow.modules.posts.models.remote_category import (
        RemoteCategory,
    )

    page = Mock()
    page._is_current_category_creation.return_value = True
    page._category_selector.selected_ids.return_value = (10,)

    WordPressCategoryCoordinator._on_wordpress_category_created(
        page,
        RemoteCategory(30, "New category"),
    )

    page._notify_post_operation.assert_called_once_with(
        NotificationSeverity.SUCCESS,
        "Category created",
        "The WordPress category was created successfully.",
    )
