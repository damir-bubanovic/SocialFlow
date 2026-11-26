"""Regression tests for credential revision change listeners."""

from threading import Event, Thread

import pytest

from socialflow.application.credentials.revision_tracking_credential_store import (
    RevisionTrackingCredentialStore,
)

from tests.application.test_revision_tracking_credential_store import (
    InMemoryCredentialStore,
)


@pytest.fixture
def backend():
    return InMemoryCredentialStore()


@pytest.fixture
def store(backend):
    return RevisionTrackingCredentialStore(backend)


def test_save_notifies_revision_listener(store):
    received = []

    store.subscribe(
        lambda key, revision: received.append((key, revision))
    )

    store.save("account-key", "sensitive-secret")

    assert received == [("account-key", 1)]


def test_delete_notifies_revision_listener(store):
    received = []

    store.save("account-key", "sensitive-secret")

    store.subscribe(
        lambda key, revision: received.append((key, revision))
    )

    store.delete("account-key")

    assert received == [("account-key", 2)]


def test_get_does_not_notify_revision_listener(store):
    received = []

    store.subscribe(
        lambda key, revision: received.append((key, revision))
    )

    assert store.get("missing-key") is None
    assert received == []


def test_identical_secret_save_notifies_listener(store):
    received = []

    store.subscribe(
        lambda key, revision: received.append((key, revision))
    )

    store.save("account-key", "same-secret")
    store.save("account-key", "same-secret")

    assert received == [
        ("account-key", 1),
        ("account-key", 2),
    ]


def test_missing_delete_notifies_listener(store):
    received = []

    store.subscribe(
        lambda key, revision: received.append((key, revision))
    )

    store.delete("missing-key")

    assert received == [("missing-key", 1)]


def test_listener_receives_independent_key_revisions(store):
    received = []

    store.subscribe(
        lambda key, revision: received.append((key, revision))
    )

    store.save("first-key", "first-secret")
    store.save("second-key", "second-secret")
    store.delete("first-key")

    assert received == [
        ("first-key", 1),
        ("second-key", 1),
        ("first-key", 2),
    ]


@pytest.mark.parametrize("mutation_kind", ["save", "delete"])
def test_failed_mutation_notifies_listener(
    store,
    backend,
    mutation_kind,
):
    received = []

    store.save("account-key", "original-secret")

    store.subscribe(
        lambda key, revision: received.append((key, revision))
    )

    if mutation_kind == "save":
        backend.fail_save = True

        with pytest.raises(RuntimeError):
            store.save("account-key", "replacement-secret")

    else:
        backend.fail_delete = True

        with pytest.raises(RuntimeError):
            store.delete("account-key")

    assert received == [("account-key", 2)]
    assert store.stable_revision("account-key") == 2


def test_duplicate_subscription_is_ignored(store):
    received = []

    def listener(key, revision):
        received.append((key, revision))

    store.subscribe(listener)
    store.subscribe(listener)

    store.save("account-key", "secret")

    assert received == [("account-key", 1)]


def test_unsubscribe_removes_listener(store):
    received = []

    def listener(key, revision):
        received.append((key, revision))

    store.subscribe(listener)

    store.save("account-key", "original-secret")

    store.unsubscribe(listener)

    store.save("account-key", "replacement-secret")

    assert received == [("account-key", 1)]


def test_unsubscribe_unknown_listener_is_harmless(store):
    def listener(key, revision):
        pytest.fail("Unregistered listener was called.")

    store.unsubscribe(listener)
    store.unsubscribe(listener)

    store.save("account-key", "secret")

    assert store.stable_revision("account-key") == 1


def test_listener_exception_does_not_interrupt_mutation(store):
    received = []

    def failing_listener(key, revision):
        raise RuntimeError("Listener failure.")

    def healthy_listener(key, revision):
        received.append((key, revision))

    store.subscribe(failing_listener)
    store.subscribe(healthy_listener)

    store.save("account-key", "secret")

    assert store.get("account-key") == "secret"
    assert received == [("account-key", 1)]
    assert store.stable_revision("account-key") == 1


@pytest.mark.parametrize("mutation_kind", ["save", "delete"])
def test_listener_observes_mutation_start(store, mutation_kind):
    received = []

    store.save("account-key", "original-secret")

    def listener(key, revision):
        received.append(
            (
                key,
                revision,
                store.stable_revision(key),
            )
        )

    store.subscribe(listener)

    if mutation_kind == "save":
        store.save("account-key", "replacement-secret")
    else:
        store.delete("account-key")

    assert received == [("account-key", 2, None)]
    assert store.stable_revision("account-key") == 2


def test_listener_runs_outside_credential_metadata_lock(store):
    completed = Event()
    observed = []
    workers = []
    callback_completed = []

    def listener(key, revision):
        def read_revision():
            try:
                observed.append(store.stable_revision(key))
            finally:
                completed.set()

        worker = Thread(
            target=read_revision,
            daemon=True,
        )

        workers.append(worker)
        worker.start()

        callback_completed.append(
            completed.wait(timeout=5)
        )

    store.subscribe(listener)

    try:
        store.save("account-key", "secret")

    finally:
        for worker in workers:
            worker.join(timeout=5)

    assert len(workers) == 1
    assert not workers[0].is_alive()
    assert callback_completed == [True]
    assert observed == [None]
    assert store.stable_revision("account-key") == 1


def test_listener_can_unsubscribe_itself(store):
    received = []

    def listener(key, revision):
        received.append((key, revision))
        store.unsubscribe(listener)

    store.subscribe(listener)

    store.save("account-key", "original-secret")
    store.save("account-key", "replacement-secret")

    assert received == [("account-key", 1)]


@pytest.mark.parametrize(
    "operation",
    ["save", "delete"],
)
@pytest.mark.parametrize(
    "interruption",
    [KeyboardInterrupt, SystemExit],
)
def test_interrupted_listener_releases_active_mutation(
    operation,
    interruption,
):
    """An interrupted listener must not strand mutation state."""
    from tests.application.test_revision_tracking_credential_store import (
        InMemoryCredentialStore,
    )
    from socialflow.application.credentials.revision_tracking_credential_store import (
        RevisionTrackingCredentialStore,
    )

    backend = InMemoryCredentialStore()
    store = RevisionTrackingCredentialStore(
        credential_store=backend,
    )

    key = "wordpress:interrupted-account:application_password"
    unrelated_key = "wordpress:unrelated-account:application_password"

    original_secret = "original-test-secret"
    replacement_secret = "replacement-test-secret"
    unrelated_secret = "unrelated-test-secret"

    store.save(key, original_secret)
    store.save(unrelated_key, unrelated_secret)

    original_revision = store.stable_revision(key)
    unrelated_revision = store.stable_revision(unrelated_key)

    assert original_revision == 1
    assert unrelated_revision == 1

    received = []

    def interrupt_listener(changed_key, revision):
        received.append((changed_key, revision))

        assert changed_key == key
        assert store.stable_revision(key) is None
        assert store.stable_revision(unrelated_key) == unrelated_revision

        raise interruption("Test listener interruption.")

    store.subscribe(interrupt_listener)

    try:
        with pytest.raises(
            interruption,
            match="Test listener interruption.",
        ):
            if operation == "save":
                store.save(key, replacement_secret)
            else:
                store.delete(key)
    finally:
        store.unsubscribe(interrupt_listener)

    assert received == [
        (key, original_revision + 1),
    ]

    # Listener dispatch was interrupted before backend mutation.
    assert store.get(key) == original_secret
    assert store.get(unrelated_key) == unrelated_secret

    # Revision advancement remains conservative.
    assert store.revision(key) == original_revision + 1

    # Interrupted dispatch must release the active mutation.
    assert store.stable_revision(key) == original_revision + 1

    assert store.stable_revision(unrelated_key) == unrelated_revision

    # The affected credential must remain usable afterward.
    if operation == "save":
        store.save(key, replacement_secret)
        assert store.get(key) == replacement_secret
    else:
        store.delete(key)
        assert store.get(key) is None

    assert store.stable_revision(key) == original_revision + 2
    assert store.stable_revision(unrelated_key) == unrelated_revision
    assert store.get(unrelated_key) == unrelated_secret
