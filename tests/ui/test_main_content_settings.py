import pytest
from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.infrastructure.storage.app_paths import AppPaths
from socialflow.infrastructure.storage.data_directory import data_directory
from socialflow.modules.posts.models.language_appearance_preferences import (
    LanguageAppearancePreferences,
    LanguageIdentificationMode,
)
from socialflow.modules.posts.repositories.json_language_appearance_repository import (
    JsonLanguageAppearanceRepository,
)
from socialflow.ui.main_content import MainContent
from socialflow.ui.main_window import MainWindow
from socialflow.ui.navigation import Navigation
from socialflow.ui.settings_page import SettingsPage

from tests.ui.main_content_fixtures import (
    isolate_socialflow_data,
)

pytestmark = pytest.mark.usefixtures(
    isolate_socialflow_data.__name__
)


def test_main_content_contains_settings_page(
    qtbot,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    assert isinstance(
        content.settings_page,
        SettingsPage,
    )

    assert content.pages.count() == 3


def test_settings_navigation_shows_settings_page(
    qtbot,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    content.navigation.tab_bar.setCurrentIndex(
        Navigation.SETTINGS_INDEX
    )

    assert (
        content.pages.currentWidget()
        is content.settings_page
    )

    content.navigation.tab_bar.setCurrentIndex(
        Navigation.POSTS_INDEX
    )

    assert (
        content.pages.currentWidget()
        is content.posts_page
    )


def test_startup_uses_default_preferences(
    qtbot,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    assert content.settings_page.preferences() == (
        LanguageAppearancePreferences()
    )

    assert content.settings_startup_notification is None

    paths = AppPaths(data_directory())

    assert not paths.language_appearance_file.exists()


def test_startup_loads_saved_preferences(
    qtbot,
) -> None:
    paths = AppPaths(data_directory())

    repository = JsonLanguageAppearanceRepository(
        paths.language_appearance_file
    )

    preferences = LanguageAppearancePreferences(
        mode=LanguageIdentificationMode.BOTH,
        english_font_family="Sans Serif",
        croatian_font_family="Serif",
    )

    repository.save(preferences)

    content = MainContent()
    qtbot.addWidget(content)

    assert content.settings_page.preferences() == (
        preferences
    )

    assert not content.settings_page.save_button.isEnabled()
    assert content.settings_startup_notification is None


def test_settings_save_persists_preferences(
    qtbot,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    page = content.settings_page

    page.mode_selector.setCurrentIndex(
        page.mode_selector.findData(
            LanguageIdentificationMode.BOTH.value
        )
    )

    expected = page.preferences()

    with qtbot.waitSignal(
        content.settings_notification_requested,
        timeout=1000,
    ) as blocker:
        page.save_button.click()

    paths = AppPaths(data_directory())

    repository = JsonLanguageAppearanceRepository(
        paths.language_appearance_file
    )

    assert repository.load() == expected
    assert not page.save_button.isEnabled()

    notification = blocker.args[0]

    assert notification.severity is (
        NotificationSeverity.SUCCESS
    )

    assert notification.title == "Settings saved"


def test_preferences_survive_main_content_restart(
    qtbot,
) -> None:
    first = MainContent()
    qtbot.addWidget(first)

    first.settings_page.mode_selector.setCurrentIndex(
        first.settings_page.mode_selector.findData(
            LanguageIdentificationMode.FONT.value
        )
    )

    expected = first.settings_page.preferences()

    first.settings_page.save_button.click()

    second = MainContent()
    qtbot.addWidget(second)

    assert second.settings_page.preferences() == expected
    assert not second.settings_page.save_button.isEnabled()


def test_failed_settings_save_preserves_form_values(
    qtbot,
    monkeypatch,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    page = content.settings_page

    page.mode_selector.setCurrentIndex(
        page.mode_selector.findData(
            LanguageIdentificationMode.BOTH.value
        )
    )

    expected = page.preferences()

    def fail_save(_preferences) -> None:
        raise OSError("Simulated storage failure.")

    monkeypatch.setattr(
        content._language_appearance_repository,
        "save",
        fail_save,
    )

    with qtbot.waitSignal(
        content.settings_notification_requested,
        timeout=1000,
    ) as blocker:
        page.save_button.click()

    assert page.preferences() == expected
    assert page.save_button.isEnabled()

    notification = blocker.args[0]

    assert notification.severity is (
        NotificationSeverity.ERROR
    )

    assert notification.title == (
        "Settings could not be saved"
    )


def test_corrupt_settings_do_not_block_startup(
    qtbot,
) -> None:
    paths = AppPaths(data_directory())

    file_path = paths.language_appearance_file

    file_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    file_path.write_text(
        "{invalid json",
        encoding="utf-8",
    )

    window = MainWindow()
    qtbot.addWidget(window)

    content = window.main_content

    assert content.settings_page.preferences() == (
        LanguageAppearancePreferences()
    )

    assert file_path.read_text(
        encoding="utf-8"
    ) == "{invalid json"

    notification = (
        window.notification_manager.history[-1]
    )

    assert notification.severity is (
        NotificationSeverity.WARNING
    )

    assert notification.title == (
        "Settings could not be loaded"
    )


def test_settings_save_notification_reaches_main_window(
    qtbot,
) -> None:
    window = MainWindow()
    qtbot.addWidget(window)

    page = window.main_content.settings_page

    page.mode_selector.setCurrentIndex(
        page.mode_selector.findData(
            LanguageIdentificationMode.BOTH.value
        )
    )

    page.save_button.click()

    notification = (
        window.notification_manager.history[-1]
    )

    assert notification.severity is (
        NotificationSeverity.SUCCESS
    )

    assert notification.source == "settings"

def test_saving_preferences_updates_existing_post_editor(
    qtbot,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    editor = content.posts_page.post_editor

    editor.text_editor.setPlainText(
        "Today we are publishing important news.\n"
        "Danas objavljujemo novu vijest."
    )

    original_post = editor.post()
    original_html = editor.text_editor.document().toHtml()

    text_changes = []

    editor.text_editor.textChanged.connect(
        lambda: text_changes.append(True)
    )

    page = content.settings_page

    page.mode_selector.setCurrentIndex(
        page.mode_selector.findData(
            LanguageIdentificationMode.FONT.value
        )
    )

    page.save_button.click()

    document = editor.text_editor.document()

    english_layout = (
        document.findBlockByNumber(0).layout()
    )

    croatian_layout = (
        document.findBlockByNumber(1).layout()
    )

    assert english_layout is not None
    assert croatian_layout is not None

    assert english_layout.formats()[0].format.fontFamilies() == [
        "Sans Serif"
    ]

    assert croatian_layout.formats()[0].format.fontFamilies() == [
        "Serif"
    ]

    assert editor.post() == original_post

    assert document.toHtml() == original_html
    assert text_changes == []