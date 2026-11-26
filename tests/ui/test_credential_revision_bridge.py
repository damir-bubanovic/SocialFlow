"""Regression tests for the credential revision Qt bridge."""

from threading import Thread

import pytest
from PySide6.QtCore import QThread

from socialflow.application.credentials.revision_tracking_credential_store import (
    RevisionTrackingCredentialStore,
)
from socialflow.ui.credential_revision_bridge import (
    CredentialRevisionBridge,
)
from tests.application.test_revision_tracking_credential_store import (
    InMemoryCredentialStore,
)


@pytest.fixture
def store():
    return RevisionTrackingCredentialStore(
        InMemoryCredentialStore()
    )


@pytest.fixture
def bridge(qtbot, store):
    instance = CredentialRevisionBridge(store)

    try:
        yield instance
    finally:
        instance.close()


def test_bridge_delivers_save_revision(qtbot, store, bridge):
    received = []

    bridge.revision_changed.connect(
        lambda key, revision: received.append((key, revision))
    )

    store.save("account-key", "sensitive-secret")

    qtbot.waitUntil(
        lambda: len(received) == 1,
        timeout=1000,
    )

    assert received == [("account-key", 1)]


def test_bridge_delivers_delete_revision(qtbot, store, bridge):
    received = []

    bridge.revision_changed.connect(
        lambda key, revision: received.append((key, revision))
    )

    store.delete("account-key")

    qtbot.waitUntil(
        lambda: len(received) == 1,
        timeout=1000,
    )

    assert received == [("account-key", 1)]


def test_bridge_queues_gui_thread_mutations(qtbot, store, bridge):
    received = []

    bridge.revision_changed.connect(
        lambda key, revision: received.append((key, revision))
    )

    store.save("account-key", "secret")

    assert received == []

    qtbot.waitUntil(
        lambda: len(received) == 1,
        timeout=1000,
    )

    assert received == [("account-key", 1)]


@pytest.mark.parametrize("mutation_kind", ["save", "delete"])
def test_bridge_delivers_background_mutation_on_gui_thread(
    qtbot,
    store,
    bridge,
    mutation_kind,
):
    received = []
    delivery_threads = []
    worker_errors = []

    gui_thread = QThread.currentThread()

    def receive(key, revision):
        received.append((key, revision))
        delivery_threads.append(QThread.currentThread())

    bridge.revision_changed.connect(receive)

    def mutate():
        try:
            if mutation_kind == "save":
                store.save("account-key", "secret")
            else:
                store.delete("account-key")
        except Exception as error:
            worker_errors.append(error)

    worker = Thread(
        target=mutate,
        daemon=True,
    )

    worker.start()
    worker.join(timeout=5)

    assert not worker.is_alive()
    assert worker_errors == []
    assert received == []

    qtbot.waitUntil(
        lambda: len(received) == 1,
        timeout=1000,
    )

    assert received == [("account-key", 1)]
    assert delivery_threads == [gui_thread]


def test_bridge_preserves_independent_key_events(
    qtbot,
    store,
    bridge,
):
    received = []

    bridge.revision_changed.connect(
        lambda key, revision: received.append((key, revision))
    )

    store.save("first-key", "first-secret")
    store.save("second-key", "second-secret")
    store.delete("first-key")

    qtbot.waitUntil(
        lambda: len(received) == 3,
        timeout=1000,
    )

    assert received == [
        ("first-key", 1),
        ("second-key", 1),
        ("first-key", 2),
    ]


def test_bridge_close_unsubscribes_exact_listener(
    store,
    bridge,
):
    assert len(store._listeners) == 1

    bridge.close()

    assert store._listeners == []


def test_bridge_close_is_idempotent(store, bridge):
    bridge.close()
    bridge.close()

    assert store._listeners == []


def test_bridge_suppresses_events_queued_before_close(
    qtbot,
    store,
    bridge,
):
    received = []

    bridge.revision_changed.connect(
        lambda key, revision: received.append((key, revision))
    )

    store.save("account-key", "secret")

    assert received == []

    bridge.close()

    qtbot.wait(20)

    assert received == []


def test_bridge_suppresses_mutations_after_close(
    qtbot,
    store,
    bridge,
):
    received = []

    bridge.revision_changed.connect(
        lambda key, revision: received.append((key, revision))
    )

    bridge.close()

    store.save("account-key", "secret")
    store.delete("account-key")

    qtbot.wait(20)

    assert received == []
    assert store.stable_revision("account-key") == 2


def test_bridge_suppresses_late_listener_callback(
    qtbot,
    store,
    bridge,
):
    received = []

    bridge.revision_changed.connect(
        lambda key, revision: received.append((key, revision))
    )

    assert len(store._listeners) == 1

    captured_listener = store._listeners[0]

    bridge.close()

    captured_listener("account-key", 1)

    qtbot.wait(20)

    assert received == []
    assert store._listeners == []


def test_closing_one_bridge_preserves_other_bridge(
    qtbot,
    store,
    bridge,
):
    first_received = []
    second_received = []

    second_bridge = CredentialRevisionBridge(store)

    try:
        bridge.revision_changed.connect(
            lambda key, revision: first_received.append(
                (key, revision)
            )
        )

        second_bridge.revision_changed.connect(
            lambda key, revision: second_received.append(
                (key, revision)
            )
        )

        assert len(store._listeners) == 2

        bridge.close()

        assert len(store._listeners) == 1

        store.save("account-key", "secret")

        qtbot.waitUntil(
            lambda: len(second_received) == 1,
            timeout=1000,
        )

        assert first_received == []
        assert second_received == [("account-key", 1)]

    finally:
        second_bridge.close()

    assert store._listeners == []
