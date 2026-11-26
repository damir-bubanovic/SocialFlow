"""Regression tests for credential acceptance ordering."""

from threading import Event, Thread

import pytest

from socialflow.application.credentials.revision_tracking_credential_store import (
    RevisionTrackingCredentialStore,
)

from tests.application.test_revision_tracking_credential_store import (
    InMemoryCredentialStore,
)


@pytest.mark.parametrize("mutation_kind", ["save", "delete"])
@pytest.mark.parametrize("mutation_scope", ["same_key", "unrelated_key"])
@pytest.mark.parametrize("ordering", ["before", "after"])
def test_credential_acceptance_ordering(
    mutation_kind,
    mutation_scope,
    ordering,
) -> None:
    """Order credential acceptance against concurrent mutations."""
    backend = InMemoryCredentialStore()
    store = RevisionTrackingCredentialStore(backend)

    key = "verification-credential"
    other_key = "unrelated-credential"

    store.save(key, "original-secret")
    store.save(other_key, "other-secret")

    original_revision = store.stable_revision(key)

    assert original_revision is not None

    mutation_key = (
        key if mutation_scope == "same_key" else other_key
    )

    begin = Event()
    completed = Event()
    errors = []

    def mutate():
        try:
            if not begin.wait(timeout=5):
                raise TimeoutError("Mutation start timed out.")

            if mutation_kind == "save":
                store.save(mutation_key, "replacement-secret")
            else:
                store.delete(mutation_key)

        except Exception as error:
            errors.append(error)

        finally:
            completed.set()

    worker = Thread(target=mutate, daemon=True)
    worker.start()

    try:
        if ordering == "before":
            begin.set()
            assert completed.wait(timeout=5)
            assert errors == []

        accepted = (
            store.stable_revision(key) == original_revision
        )

        if ordering == "after":
            assert not completed.is_set()
            begin.set()
            assert completed.wait(timeout=5)
            assert errors == []

        expected_acceptance = (
            ordering == "after"
            or mutation_scope == "unrelated_key"
        )

        assert accepted is expected_acceptance

        if mutation_scope == "same_key":
            assert (
                store.stable_revision(key)
                == original_revision + 1
            )
        else:
            assert (
                store.stable_revision(key)
                == original_revision
            )

    finally:
        begin.set()
        worker.join(timeout=5)

    assert not worker.is_alive()
    assert errors == []
