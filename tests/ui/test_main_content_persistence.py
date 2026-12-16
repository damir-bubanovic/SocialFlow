"""MainContent persistence tests."""

import pytest
import json
from socialflow.ui.main_content import MainContent
from socialflow.modules.accounts.models.account import Account
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.repositories.json_account_repository import (
    JsonAccountRepository,
)
from socialflow.infrastructure.storage.app_paths import AppPaths
from socialflow.infrastructure.storage.data_directory import data_directory

from tests.ui.main_content_fixtures import (
    isolate_socialflow_data as isolate_socialflow_data,
)


def test_main_content_migrates_legacy_publications_on_startup(
    qtbot,
) -> None:
    paths = AppPaths(data_directory())

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    account_repository = JsonAccountRepository(
        paths.accounts_file
    )
    account_repository.add(account)

    legacy_publication = {
        "id": "12345678-1234-5678-1234-567812345678",
        "account": {
            "name": "Main Facebook",
            "destination": "facebook",
        },
        "post": {
            "text": "Legacy publication",
            "language": "EN",
        },
        "published_at": "2026-10-05T21:30:00",
    }

    paths.publications_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    paths.publications_file.write_text(
        json.dumps([legacy_publication]),
        encoding="utf-8",
    )

    # Initializing MainContent must trigger migration.
    content = MainContent()
    qtbot.addWidget(content)

    stored_publications = json.loads(
        paths.publications_file.read_text(
            encoding="utf-8",
        )
    )

    assert len(stored_publications) == 1

    assert (
        stored_publications[0]["account"]["id"]
        == str(account.id)
    )

    assert (
        stored_publications[0]["post"]["text"]
        == "Legacy publication"
    )


@pytest.mark.parametrize(
    "invalid_content",
    (
        "{invalid json",
        "{}",
        "[null]",
        '[{"account": null}]',
        '[{"account": {}, "post": {}}]',
    ),
)
def test_main_content_reports_corrupted_publication_history(
    qtbot,
    invalid_content: str,
) -> None:
    assert qtbot is not None

    paths = AppPaths(data_directory())

    paths.publications_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    paths.accounts_file.write_text(
        "[]",
        encoding="utf-8",
    )

    paths.publications_file.write_text(
        invalid_content,
        encoding="utf-8",
    )

    original_history = paths.publications_file.read_bytes()
    original_accounts = paths.accounts_file.read_bytes()

    with pytest.raises(
        RuntimeError,
        match="Could not load publication history",
    ) as captured:
        MainContent()

    assert isinstance(
        captured.value.__cause__,
        ValueError,
    )

    assert (
        paths.publications_file.read_bytes()
        == original_history
    )

    assert (
        paths.accounts_file.read_bytes()
        == original_accounts
    )

    assert not list(
        paths.publications_file.parent.glob(
            ".publications_*.tmp"
        )
    )


def test_main_content_reports_publication_history_io_failure(
    qtbot,
    monkeypatch,
) -> None:
    from socialflow.modules.posts.repositories.json_publication_repository import (
        JsonPublicationRepository,
    )

    assert qtbot is not None

    paths = AppPaths(data_directory())

    paths.publications_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    paths.accounts_file.write_text(
        "[]",
        encoding="utf-8",
    )

    paths.publications_file.write_text(
        "[]",
        encoding="utf-8",
    )

    original_history = paths.publications_file.read_bytes()
    original_accounts = paths.accounts_file.read_bytes()

    failure = PermissionError(
        "Simulated publication history access failure"
    )

    def fail_migration(_self):
        raise failure

    monkeypatch.setattr(
        JsonPublicationRepository,
        "migrate_legacy_records",
        fail_migration,
    )

    with pytest.raises(
        RuntimeError,
        match="Could not load publication history",
    ) as captured:
        MainContent()

    assert captured.value.__cause__ is failure

    assert (
        paths.publications_file.read_bytes()
        == original_history
    )

    assert (
        paths.accounts_file.read_bytes()
        == original_accounts
    )

    assert not list(
        paths.publications_file.parent.glob(
            ".publications_*.tmp"
        )
    )
