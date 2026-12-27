from pathlib import Path


class AppPaths:
    """Provides paths used for SocialFlow application data."""

    def __init__(self, data_directory: Path) -> None:
        self._data_directory = data_directory

    @property
    def accounts_file(self) -> Path:
        """Return the path to persistent account storage."""
        return self._data_directory / "accounts.json"

    @property
    def pending_credential_cleanup_file(self) -> Path:
        """Return the path to pending credential cleanup records."""
        return self._data_directory / "pending_credential_cleanup.json"

    @property
    def publications_file(self) -> Path:
        """Return the path to persistent publication history."""
        return self._data_directory / "publications.json"

    @property
    def language_appearance_file(self) -> Path:
        """Return the path to language appearance preferences."""
        return self._data_directory / "language_appearance.json"

    @property
    def prepared_images_directory(self) -> Path:
        """Return the directory for destination-prepared images."""
        return self._data_directory / "prepared_images"

    @property
    def publication_images_directory(self) -> Path:
        """Return the directory for persistent publication images."""
        return self._data_directory / "publication_images"