import json
import os
import stat
from pathlib import Path

import pytest

from socialflow.modules.posts.models.language_appearance_preferences import (
    LanguageAppearancePreferences,
    LanguageIdentificationMode,
)
from socialflow.modules.posts.repositories.json_language_appearance_repository import (
    JsonLanguageAppearanceRepository,
)


def test_missing_file_returns_default_preferences(
    tmp_path,
) -> None:
    file_path = tmp_path / "language_appearance.json"

    repository = JsonLanguageAppearanceRepository(
        file_path
    )

    assert repository.load() == (
        LanguageAppearancePreferences()
    )

    assert not file_path.exists()


@pytest.mark.parametrize(
    "mode",
    [
        LanguageIdentificationMode.UNDERLINE,
        LanguageIdentificationMode.FONT,
        LanguageIdentificationMode.BOTH,
    ],
)
def test_preferences_survive_repository_reload(
    tmp_path,
    mode: LanguageIdentificationMode,
) -> None:
    file_path = tmp_path / "language_appearance.json"

    preferences = LanguageAppearancePreferences(
        mode=mode,
        english_font_family="Arial",
        croatian_font_family="Georgia",
    )

    repository = JsonLanguageAppearanceRepository(
        file_path
    )

    repository.save(preferences)

    reloaded = JsonLanguageAppearanceRepository(
        file_path
    )

    assert reloaded.load() == preferences


def test_save_creates_storage_directory(
    tmp_path,
) -> None:
    file_path = (
        tmp_path
        / "socialflow"
        / "language_appearance.json"
    )

    repository = JsonLanguageAppearanceRepository(
        file_path
    )

    repository.save(
        LanguageAppearancePreferences()
    )

    assert file_path.is_file()


def test_save_writes_expected_json_structure(
    tmp_path,
) -> None:
    file_path = tmp_path / "language_appearance.json"

    repository = JsonLanguageAppearanceRepository(
        file_path
    )

    repository.save(
        LanguageAppearancePreferences(
            mode=LanguageIdentificationMode.BOTH,
            english_font_family="Arial",
            croatian_font_family="Georgia",
        )
    )

    data = json.loads(
        file_path.read_text(encoding="utf-8")
    )

    assert data == {
        "version": 1,
        "mode": "both",
        "english_font_family": "Arial",
        "croatian_font_family": "Georgia",
    }


def test_save_preserves_unicode_font_names(
    tmp_path,
) -> None:
    file_path = tmp_path / "language_appearance.json"

    repository = JsonLanguageAppearanceRepository(
        file_path
    )

    preferences = LanguageAppearancePreferences(
        mode=LanguageIdentificationMode.FONT,
        english_font_family="Čćžšđ",
        croatian_font_family="ŽČĆŠĐ",
    )

    repository.save(preferences)

    assert repository.load() == preferences

    content = file_path.read_text(encoding="utf-8")

    assert "Čćžšđ" in content
    assert "ŽČĆŠĐ" in content


def test_save_replaces_existing_preferences(
    tmp_path,
) -> None:
    repository = JsonLanguageAppearanceRepository(
        tmp_path / "language_appearance.json"
    )

    repository.save(
        LanguageAppearancePreferences()
    )

    updated = LanguageAppearancePreferences(
        mode=LanguageIdentificationMode.BOTH,
        english_font_family="Verdana",
        croatian_font_family="Times New Roman",
    )

    repository.save(updated)

    assert repository.load() == updated


@pytest.mark.parametrize(
    "content",
    [
        "",
        "{",
        "null",
        "[]",
        "{}",
        '{"version": 2}',
        '{"version": true}',
        '{"version": "1"}',
        '{"version": 1}',
    ],
)
def test_invalid_storage_is_rejected(
    tmp_path,
    content,
) -> None:
    file_path = tmp_path / "language_appearance.json"

    file_path.write_text(
        content,
        encoding="utf-8",
    )

    repository = JsonLanguageAppearanceRepository(
        file_path
    )

    with pytest.raises(
        ValueError,
        match="storage contains invalid data",
    ):
        repository.load()

    assert file_path.read_text(
        encoding="utf-8"
    ) == content


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("mode", "invalid"),
        ("mode", None),
        ("mode", 123),
        ("english_font_family", ""),
        ("english_font_family", None),
        ("croatian_font_family", 123),
        ("croatian_font_family", " "),
    ],
)
def test_invalid_stored_preferences_are_rejected(
    tmp_path,
    field,
    value,
) -> None:
    file_path = tmp_path / "language_appearance.json"

    data = {
        "version": 1,
        "mode": "both",
        "english_font_family": "Arial",
        "croatian_font_family": "Georgia",
        field: value,
    }

    file_path.write_text(
        json.dumps(data),
        encoding="utf-8",
    )

    repository = JsonLanguageAppearanceRepository(
        file_path
    )

    with pytest.raises(
        ValueError,
        match="storage contains invalid data",
    ):
        repository.load()


def test_failed_save_preserves_existing_preferences(
    tmp_path,
    monkeypatch,
) -> None:
    file_path = tmp_path / "language_appearance.json"

    repository = JsonLanguageAppearanceRepository(
        file_path
    )

    original = LanguageAppearancePreferences()

    repository.save(original)

    original_content = file_path.read_bytes()

    def fail_replace(
        _source,
        _destination,
    ) -> None:
        raise OSError("Simulated replacement failure.")

    monkeypatch.setattr(
        os,
        "replace",
        fail_replace,
    )

    updated = LanguageAppearancePreferences(
        mode=LanguageIdentificationMode.BOTH,
    )

    with pytest.raises(
        OSError,
        match="Simulated replacement failure",
    ):
        repository.save(updated)

    assert file_path.read_bytes() == original_content
    assert repository.load() == original
    assert list(tmp_path.iterdir()) == [file_path]


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem permissions required",
)
def test_preferences_file_has_private_permissions(
    tmp_path,
) -> None:
    directory = tmp_path / "socialflow"
    file_path = directory / "language_appearance.json"

    repository = JsonLanguageAppearanceRepository(
        file_path
    )

    repository.save(
        LanguageAppearancePreferences()
    )

    assert stat.S_IMODE(
        directory.stat().st_mode
    ) == 0o700

    assert stat.S_IMODE(
        file_path.stat().st_mode
    ) == 0o600


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
def test_repository_rejects_symlink(
    tmp_path: Path,
) -> None:
    external_file = tmp_path / "external.json"

    external_file.write_text(
        "External content",
        encoding="utf-8",
    )

    file_path = tmp_path / "language_appearance.json"

    file_path.symlink_to(external_file)

    repository = JsonLanguageAppearanceRepository(
        file_path
    )

    with pytest.raises(OSError):
        repository.load()

    with pytest.raises(OSError):
        repository.save(
            LanguageAppearancePreferences()
        )

    assert file_path.is_symlink()

    assert external_file.read_text(
        encoding="utf-8"
    ) == "External content"