from threading import Event, Thread

import pytest

from socialflow.application.credentials.credential_store import (
    CredentialStore,
)
from socialflow.application.credentials.pending_cleanup_guarded_credential_store import (
    PendingCleanupGuardedCredentialStore,
)
from socialflow.application.credentials.revision_tracking_credential_store import (
    RevisionTrackingCredentialStore,
)


KEY = "wordpress:account-1:application_password"
OTHER_KEY = "facebook:account-2:page_access_token"


class InMemoryCredentialStore(CredentialStore):
    """Credential backend used exclusively by revision tracking tests."""

    def __init__(self) -> None:
        self.secrets: dict[str, str] = {}
        self.fail_save = False
        self.fail_delete = False

    def save(self, key: str, secret: str) -> None:
        self.secrets[key] = secret

        if self.fail_save:
            raise RuntimeError("Storage operation failed.")

    def get(self, key: str) -> str | None:
        return self.secrets.get(key)

    def delete(self, key: str) -> None:
        self.secrets.pop(key, None)

        if self.fail_delete:
            raise RuntimeError("Storage operation failed.")


@pytest.fixture
def backend():
    return InMemoryCredentialStore()


@pytest.fixture
def store(backend):
    return RevisionTrackingCredentialStore(backend)


def test_initial_revision_is_zero(store) -> None:
    assert store.revision(KEY) == 0


def test_get_does_not_change_revision(store, backend) -> None:
    backend.save(KEY, "original-secret")

    assert store.get(KEY) == "original-secret"
    assert store.revision(KEY) == 0


def test_get_missing_credential_does_not_change_revision(
    store,
) -> None:
    assert store.get(KEY) is None
    assert store.revision(KEY) == 0


def test_save_stores_secret_and_advances_revision(
    store,
    backend,
) -> None:
    store.save(KEY, "original-secret")

    assert backend.get(KEY) == "original-secret"
    assert store.revision(KEY) == 1


def test_replacement_advances_revision(store) -> None:
    store.save(KEY, "original-secret")
    store.save(KEY, "replacement-secret")

    assert store.get(KEY) == "replacement-secret"
    assert store.revision(KEY) == 2


def test_saving_identical_secret_advances_revision(
    store,
) -> None:
    store.save(KEY, "original-secret")
    store.save(KEY, "original-secret")

    assert store.revision(KEY) == 2


def test_delete_removes_secret_and_advances_revision(
    store,
    backend,
) -> None:
    store.save(KEY, "original-secret")
    store.delete(KEY)

    assert backend.get(KEY) is None
    assert store.revision(KEY) == 2


def test_deleting_missing_credential_advances_revision(
    store,
) -> None:
    store.delete(KEY)

    assert store.revision(KEY) == 1


def test_revisions_are_independent_per_key(store) -> None:
    store.save(KEY, "original-secret")
    store.save(OTHER_KEY, "other-secret")
    store.save(OTHER_KEY, "replacement-secret")
    store.delete(OTHER_KEY)

    assert store.revision(KEY) == 1
    assert store.revision(OTHER_KEY) == 3
    assert store.get(KEY) == "original-secret"


def test_replacement_and_restoration_advance_revision(
    store,
) -> None:
    store.save(KEY, "original-secret")
    original_revision = store.revision(KEY)

    store.save(KEY, "replacement-secret")
    store.save(KEY, "original-secret")

    assert store.get(KEY) == "original-secret"
    assert store.revision(KEY) == original_revision + 2


def test_failed_save_invalidates_previous_revision(
    store,
    backend,
) -> None:
    store.save(KEY, "original-secret")
    backend.fail_save = True

    with pytest.raises(RuntimeError, match="Storage operation failed"):
        store.save(KEY, "replacement-secret")

    assert store.revision(KEY) == 2
    assert backend.get(KEY) == "replacement-secret"


def test_failed_delete_invalidates_previous_revision(
    store,
    backend,
) -> None:
    store.save(KEY, "original-secret")
    backend.fail_delete = True

    with pytest.raises(RuntimeError, match="Storage operation failed"):
        store.delete(KEY)

    assert store.revision(KEY) == 2
    assert backend.get(KEY) is None


def test_initial_stable_revision(store) -> None:
    assert store.stable_revision(KEY) == 0


def test_completed_mutation_has_stable_revision(store) -> None:
    store.save(KEY, "original-secret")

    assert store.stable_revision(KEY) == 1

    store.delete(KEY)

    assert store.stable_revision(KEY) == 2


@pytest.mark.parametrize("operation", ["save", "delete"])
def test_active_mutation_has_no_stable_revision(
    store,
    backend,
    monkeypatch,
    operation,
) -> None:
    entered = Event()
    release = Event()
    errors = []

    original_operation = getattr(backend, operation)

    def blocking_operation(*args):
        entered.set()

        if not release.wait(timeout=5):
            raise TimeoutError("Mutation release timed out.")

        return original_operation(*args)

    monkeypatch.setattr(
        backend,
        operation,
        blocking_operation,
    )

    def mutate():
        try:
            if operation == "save":
                store.save(KEY, "replacement-secret")
            else:
                store.delete(KEY)
        except Exception as error:
            errors.append(error)

    thread = Thread(target=mutate, daemon=True)
    thread.start()

    try:
        assert entered.wait(timeout=5)
        assert store.revision(KEY) == 1
        assert store.stable_revision(KEY) is None
        assert store.stable_revision(OTHER_KEY) == 0
    finally:
        release.set()
        thread.join(timeout=5)

    assert not thread.is_alive()
    assert errors == []
    assert store.stable_revision(KEY) == 1


@pytest.mark.parametrize("operation", ["save", "delete"])
def test_failed_mutation_restores_stable_revision(
    store,
    backend,
    operation,
) -> None:
    store.save(KEY, "original-secret")

    setattr(backend, f"fail_{operation}", True)

    with pytest.raises(RuntimeError):
        if operation == "save":
            store.save(KEY, "replacement-secret")
        else:
            store.delete(KEY)

    assert store.stable_revision(KEY) == 2


@pytest.mark.parametrize("first_operation", ["save", "delete"])
def test_overlapping_mutations_remain_unstable(
    store,
    backend,
    monkeypatch,
    first_operation,
) -> None:
    entered_first = Event()
    entered_second = Event()
    release_first = Event()
    release_second = Event()
    errors = []

    def wait_for_release(entered, release):
        entered.set()

        if not release.wait(timeout=5):
            raise TimeoutError("Mutation release timed out.")

    def blocking_save(key, secret):
        if first_operation == "save":
            wait_for_release(entered_first, release_first)
        else:
            wait_for_release(entered_second, release_second)

    def blocking_delete(key):
        if first_operation == "delete":
            wait_for_release(entered_first, release_first)
        else:
            wait_for_release(entered_second, release_second)

    monkeypatch.setattr(backend, "save", blocking_save)
    monkeypatch.setattr(backend, "delete", blocking_delete)

    def mutate(operation):
        try:
            if operation == "save":
                store.save(KEY, "replacement-secret")
            else:
                store.delete(KEY)
        except Exception as error:
            errors.append(error)

    second_operation = (
        "delete" if first_operation == "save" else "save"
    )

    first = Thread(
        target=mutate,
        args=(first_operation,),
        daemon=True,
    )

    second = Thread(
        target=mutate,
        args=(second_operation,),
        daemon=True,
    )

    first.start()

    try:
        assert entered_first.wait(timeout=5)

        second.start()

        assert entered_second.wait(timeout=5)
        assert store.revision(KEY) == 2
        assert store.stable_revision(KEY) is None

        release_first.set()
        first.join(timeout=5)

        assert not first.is_alive()
        assert second.is_alive()
        assert store.stable_revision(KEY) is None
    finally:
        release_first.set()
        release_second.set()

        first.join(timeout=5)

        if second.ident is not None:
            second.join(timeout=5)

    assert not first.is_alive()
    assert not second.is_alive()
    assert errors == []
    assert store.stable_revision(KEY) == 2


class InMemoryCleanupRepository:
    """Pending cleanup repository for decorator compatibility tests."""

    def __init__(self) -> None:
        self.pending: set[str] = set()
        self.fail_read = False

    def all(self) -> tuple[str, ...]:
        if self.fail_read:
            raise OSError("Cleanup repository unavailable.")

        return tuple(self.pending)


@pytest.fixture
def cleanup_repository():
    return InMemoryCleanupRepository()


@pytest.fixture
def guarded_store(store, cleanup_repository):
    return PendingCleanupGuardedCredentialStore(
        credential_store=store,
        cleanup_repository=cleanup_repository,
    )


def test_guarded_save_advances_revision(
    guarded_store,
    store,
    backend,
) -> None:
    guarded_store.save(KEY, "original-secret")

    assert backend.get(KEY) == "original-secret"
    assert store.stable_revision(KEY) == 1


def test_guarded_replacement_advances_revision(
    guarded_store,
    store,
) -> None:
    guarded_store.save(KEY, "original-secret")
    guarded_store.save(KEY, "replacement-secret")

    assert guarded_store.get(KEY) == "replacement-secret"
    assert store.stable_revision(KEY) == 2


def test_pending_cleanup_rejects_save_without_revision_change(
    guarded_store,
    store,
    cleanup_repository,
) -> None:
    guarded_store.save(KEY, "original-secret")
    cleanup_repository.pending.add(KEY)

    with pytest.raises(
        ValueError,
        match="Credential cannot be saved while cleanup is pending",
    ):
        guarded_store.save(KEY, "replacement-secret")

    assert guarded_store.get(KEY) == "original-secret"
    assert store.stable_revision(KEY) == 1


def test_pending_cleanup_for_other_key_does_not_block_save(
    guarded_store,
    store,
    cleanup_repository,
) -> None:
    cleanup_repository.pending.add(OTHER_KEY)

    guarded_store.save(KEY, "original-secret")

    assert guarded_store.get(KEY) == "original-secret"
    assert store.stable_revision(KEY) == 1
    assert store.stable_revision(OTHER_KEY) == 0


def test_guarded_get_does_not_change_revision(
    guarded_store,
    store,
    cleanup_repository,
) -> None:
    guarded_store.save(KEY, "original-secret")
    cleanup_repository.pending.add(KEY)

    assert guarded_store.get(KEY) == "original-secret"
    assert store.stable_revision(KEY) == 1


def test_guarded_delete_advances_revision_during_pending_cleanup(
    guarded_store,
    store,
    cleanup_repository,
) -> None:
    guarded_store.save(KEY, "original-secret")
    cleanup_repository.pending.add(KEY)

    guarded_store.delete(KEY)

    assert guarded_store.get(KEY) is None
    assert store.stable_revision(KEY) == 2
    assert KEY in cleanup_repository.pending


def test_guarded_backend_failure_invalidates_revision(
    guarded_store,
    store,
    backend,
) -> None:
    guarded_store.save(KEY, "original-secret")
    backend.fail_save = True

    with pytest.raises(RuntimeError):
        guarded_store.save(KEY, "replacement-secret")

    assert store.stable_revision(KEY) == 2


def test_cleanup_repository_failure_preserves_revision(
    guarded_store,
    store,
    cleanup_repository,
) -> None:
    guarded_store.save(KEY, "original-secret")
    cleanup_repository.fail_read = True

    with pytest.raises(
        OSError,
        match="Cleanup repository unavailable",
    ):
        guarded_store.save(KEY, "replacement-secret")

    assert guarded_store.get(KEY) == "original-secret"
    assert store.stable_revision(KEY) == 1
