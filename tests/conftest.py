"""Isolate automated tests from real SocialFlow application data."""

import keyring
import pytest
from keyring.errors import PasswordDeleteError

from socialflow.infrastructure.storage.data_directory import (
    data_directory,
)


@pytest.fixture(autouse=True)
def isolate_application_test_state(tmp_path, monkeypatch) -> None:
    """Isolate application storage and credentials for each test."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))

    if not data_directory().resolve().is_relative_to(
        tmp_path.resolve()
    ):
        raise RuntimeError(
            "Test application data directory is not isolated."
        )

    secrets: dict[tuple[str, str], str] = {}

    def get_password(
        service_name: str,
        username: str,
    ) -> str | None:
        return secrets.get((service_name, username))

    def set_password(
        service_name: str,
        username: str,
        password: str,
    ) -> None:
        secrets[(service_name, username)] = password

    def delete_password(
        service_name: str,
        username: str,
    ) -> None:
        key = (service_name, username)

        if key not in secrets:
            raise PasswordDeleteError(
                "Test credential does not exist."
            )

        del secrets[key]

    monkeypatch.setattr(
        keyring,
        "get_password",
        get_password,
    )

    monkeypatch.setattr(
        keyring,
        "set_password",
        set_password,
    )

    monkeypatch.setattr(
        keyring,
        "delete_password",
        delete_password,
    )