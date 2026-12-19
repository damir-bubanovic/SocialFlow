import json
import os
import tempfile
from pathlib import Path
from uuid import UUID

from socialflow.infrastructure.storage.private_storage import (
    ensure_private_directory,
    read_private_text,
    secure_existing_file,
)


class JsonPendingCredentialCleanupRepository:
    """Persist credential cleanup requests without storing secrets."""

    def __init__(self, file_path: Path) -> None:
        self._file_path = file_path

    def all(self) -> tuple[str, ...]:
        try:
            data = json.loads(
                read_private_text(self._file_path)
            )
        except FileNotFoundError:
            return ()
        except (json.JSONDecodeError, UnicodeError) as exc:
            raise ValueError("Invalid credential cleanup journal.") from exc

        if not isinstance(data, list):
            raise ValueError("Invalid credential cleanup journal.")

        if not all(
            isinstance(key, str) and self._is_valid_key(key)
            for key in data
        ):
            raise ValueError("Invalid credential cleanup journal.")

        if len(data) != len(set(data)):
            raise ValueError("Duplicate credential cleanup entries.")

        return tuple(data)

    def add(self, key: str) -> None:
        if not self._is_valid_key(key):
            raise ValueError("Invalid credential cleanup key.")

        pending = list(self.all())

        if key in pending:
            return

        pending.append(key)
        self._save(pending)

    def remove(self, key: str) -> None:
        pending = list(self.all())

        if key not in pending:
            return

        pending.remove(key)
        self._save(pending)

    @staticmethod
    def _is_valid_key(key: str) -> bool:
        """Validate legacy and identity-bound credential cleanup keys."""
        if not isinstance(key, str):
            return False

        parts = key.split(":")

        if len(parts) == 3:
            platform, account_id, credential_type = parts

            expected_types = {
                "wordpress": ("application_password",),
                "facebook": (
                    "page_access_token",
                    "user_access_token",
                ),
                "instagram": (
                    "access_token",
                    "user_access_token",
                ),
            }

            if credential_type not in expected_types.get(
                    platform,
                    (),
            ):
                return False

        elif len(parts) == 4:
            platform, account_id, instagram_user_id, credential_type = parts

            if platform != "instagram":
                return False

            if credential_type != "access_token":
                return False

            if not (
                    instagram_user_id.isascii()
                    and instagram_user_id.isdecimal()
            ):
                return False

        else:
            return False

        try:
            return str(UUID(account_id)) == account_id
        except ValueError:
            return False

    def _save(self, pending: list[str]) -> None:
        ensure_private_directory(self._file_path.parent)
        secure_existing_file(self._file_path)

        content = json.dumps(
            pending,
            ensure_ascii=False,
            indent=2,
        )

        descriptor, temporary_path = tempfile.mkstemp(
            prefix=f".{self._file_path.name}.",
            suffix=".tmp",
            dir=self._file_path.parent,
        )

        try:
            try:
                with os.fdopen(
                    descriptor,
                    "w",
                    encoding="utf-8",
                ) as temporary_file:
                    temporary_file.write(content)
            except BaseException:
                try:
                    os.close(descriptor)
                except OSError:
                    pass
                raise

            os.replace(
                temporary_path,
                self._file_path,
            )
        finally:
            try:
                os.unlink(temporary_path)
            except FileNotFoundError:
                pass