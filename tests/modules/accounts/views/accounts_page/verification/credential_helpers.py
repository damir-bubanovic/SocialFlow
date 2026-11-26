from socialflow.application.credentials.credential_store import (
    CredentialStore,
)


class InMemoryCredentialStore(CredentialStore):
    """Isolated credential backend for verification context tests."""

    def __init__(self) -> None:
        self._secrets: dict[str, str] = {}
        self.fail_save = False

    def save(self, key: str, secret: str) -> None:
        self._secrets[key] = secret

        if self.fail_save:
            raise OSError("Credential mutation failed.")

    def get(self, key: str) -> str | None:
        return self._secrets.get(key)

    def delete(self, key: str) -> None:
        self._secrets.pop(key, None)
