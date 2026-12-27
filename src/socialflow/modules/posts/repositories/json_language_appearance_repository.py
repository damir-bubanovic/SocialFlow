import json
import os
import tempfile
from pathlib import Path

from socialflow.infrastructure.storage.private_storage import (
    ensure_private_directory,
    read_private_text,
    secure_existing_file,
)
from socialflow.modules.posts.models.language_appearance_preferences import (
    LanguageAppearancePreferences,
    LanguageIdentificationMode,
)


class JsonLanguageAppearanceRepository:
    """Persist editor language appearance preferences."""

    def __init__(self, file_path: Path) -> None:
        self._file_path = file_path

    def load(self) -> LanguageAppearancePreferences:
        """Load stored preferences or return the defaults."""
        try:
            content = read_private_text(self._file_path)

            data = json.loads(content)

            if not isinstance(data, dict):
                raise ValueError(
                    "Invalid preferences structure."
                )

            version = data.get("version")

            if type(version) is not int or version != 1:
                raise ValueError(
                    "Unsupported preferences version."
                )

            return LanguageAppearancePreferences(
                mode=LanguageIdentificationMode(
                    data["mode"]
                ),
                english_font_family=data["english_font_family"],
                croatian_font_family=data["croatian_font_family"],
            )

        except FileNotFoundError:
            return LanguageAppearancePreferences()

        except (ValueError, TypeError, KeyError) as error:
            raise ValueError(
                "Language appearance storage contains invalid data."
            ) from error

    def save(
        self,
        preferences: LanguageAppearancePreferences,
    ) -> None:
        """Atomically save language appearance preferences."""
        if not isinstance(
            preferences,
            LanguageAppearancePreferences,
        ):
            raise ValueError(
                "Invalid language appearance preferences."
            )

        data = {
            "version": 1,
            "mode": preferences.mode.value,
            "english_font_family": (
                preferences.english_font_family
            ),
            "croatian_font_family": (
                preferences.croatian_font_family
            ),
        }

        content = json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
        )

        ensure_private_directory(
            self._file_path.parent
        )

        secure_existing_file(
            self._file_path
        )

        temporary_path: Path | None = None

        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                prefix=f".{self._file_path.name}.",
                suffix=".tmp",
                dir=self._file_path.parent,
                delete=False,
            ) as temporary_file:
                temporary_path = Path(
                    temporary_file.name
                )

                temporary_file.write(content)

            os.replace(
                temporary_path,
                self._file_path,
            )

        finally:
            if temporary_path is not None:
                temporary_path.unlink(
                    missing_ok=True
                )