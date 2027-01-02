"""Independent tests for publication history persistence."""

from unittest.mock import Mock, patch

import pytest

from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.services import publication_history_recorder
from socialflow.modules.posts.services.publication_history_recorder import (
    PublicationHistoryRecorder,
)


@pytest.fixture
def dependencies():
    account = Mock()
    account.destination = PublishingDestination.WORDPRESS

    return {
        "account": account,
        "post": Mock(),
        "publication_repository": Mock(),
        "publication_id_generator": Mock(),
        "clock": Mock(),
        "logger": Mock(),
    }


def test_successful_publication_is_recorded(dependencies):
    with patch.object(
        publication_history_recorder,
        "Publication",
    ) as publication:
        result = PublicationHistoryRecorder.record(**dependencies)

    assert result is None

    publication.assert_called_once_with(
        id=dependencies["publication_id_generator"].generate.return_value,
        account=dependencies["account"],
        post=dependencies["post"],
        published_at=dependencies["clock"].now.return_value,
    )

    dependencies["publication_repository"].add.assert_called_once_with(
        publication.return_value,
    )

    dependencies["logger"].error.assert_not_called()


@pytest.mark.parametrize("missing", [
    ("publication_repository",),
    ("clock",),
    ("publication_repository", "clock"),
])
def test_missing_optional_dependencies_skip_persistence(
    dependencies,
    missing,
):
    original = dependencies.copy()

    for name in missing:
        dependencies[name] = None

    with patch.object(
        publication_history_recorder,
        "Publication",
    ) as publication:
        result = PublicationHistoryRecorder.record(**dependencies)

    assert result is None

    original["publication_id_generator"].generate.assert_not_called()
    original["clock"].now.assert_not_called()
    original["publication_repository"].add.assert_not_called()
    original["logger"].error.assert_not_called()
    publication.assert_not_called()


def test_persistence_execution_order(dependencies):
    manager = Mock()

    manager.attach_mock(
        dependencies["publication_id_generator"].generate,
        "generate",
    )

    manager.attach_mock(
        dependencies["clock"].now,
        "now",
    )

    manager.attach_mock(
        dependencies["publication_repository"].add,
        "add",
    )

    with patch.object(
        publication_history_recorder,
        "Publication",
    ) as publication:
        manager.attach_mock(publication, "publication")

        result = PublicationHistoryRecorder.record(**dependencies)

    assert result is None

    assert [
        entry[0] for entry in manager.mock_calls
    ] == [
        "generate",
        "now",
        "publication",
        "add",
    ]


@pytest.mark.parametrize("stage", [
    "generate",
    "now",
    "publication",
    "add",
])
@pytest.mark.parametrize("error_type", [
    RuntimeError,
    ValueError,
    OSError,
    TypeError,
])
def test_persistence_failure_returns_original_exception(
    dependencies,
    stage,
    error_type,
):
    error = error_type("private persistence information")

    with patch.object(
        publication_history_recorder,
        "Publication",
    ) as publication:
        operations = {
            "generate": (
                dependencies["publication_id_generator"].generate
            ),
            "now": dependencies["clock"].now,
            "publication": publication,
            "add": dependencies["publication_repository"].add,
        }

        operations[stage].side_effect = error

        result = PublicationHistoryRecorder.record(**dependencies)

        assert result is error

        order = tuple(operations)
        failed_index = order.index(stage)

        for index, name in enumerate(order):
            if index <= failed_index:
                operations[name].assert_called_once()
            else:
                operations[name].assert_not_called()

    logger = dependencies["logger"]
    logger.error.assert_called_once()

    message, destination, diagnostic = logger.error.call_args.args

    assert message == (
        "Publication history persistence failed "
        "for destination %s: %s"
    )
    assert destination == dependencies["account"].destination

    assert diagnostic.startswith(
        f"exception={error_type.__name__} | source="
    )
    assert "category=" not in diagnostic
    assert "reason=" not in diagnostic

    assert "private persistence information" not in repr(
        logger.mock_calls
    )


@pytest.mark.parametrize("destination", [
    PublishingDestination.FACEBOOK,
    PublishingDestination.INSTAGRAM,
    PublishingDestination.WORDPRESS,
])
def test_failure_logging_preserves_destination(
    dependencies,
    destination,
):
    dependencies["account"].destination = destination

    error = OSError("private storage path")
    dependencies["publication_repository"].add.side_effect = error

    with patch.object(
        publication_history_recorder,
        "Publication",
    ):
        result = PublicationHistoryRecorder.record(**dependencies)

    assert result is error

    logger = dependencies["logger"]
    logger.error.assert_called_once()

    message, logged_destination, diagnostic = (
        logger.error.call_args.args
    )

    assert message == (
        "Publication history persistence failed "
        "for destination %s: %s"
    )
    assert logged_destination == destination

    assert diagnostic.startswith(
        "exception=OSError | source="
    )
    assert "private storage path" not in diagnostic
    assert "category=" not in diagnostic
    assert "reason=" not in diagnostic


@pytest.mark.parametrize("error_type", [
    KeyboardInterrupt,
    SystemExit,
])
def test_base_exceptions_are_not_swallowed(
    dependencies,
    error_type,
):
    error = error_type()

    dependencies["publication_id_generator"].generate.side_effect = error

    with pytest.raises(error_type) as caught:
        PublicationHistoryRecorder.record(**dependencies)

    assert caught.value is error

    dependencies["clock"].now.assert_not_called()
    dependencies["publication_repository"].add.assert_not_called()
    dependencies["logger"].error.assert_not_called()


def test_persistence_failure_does_not_contaminate_next_operation(
    dependencies,
):
    error = OSError("first operation failed")

    repository = dependencies["publication_repository"]

    repository.add.side_effect = [error, None]

    with patch.object(
        publication_history_recorder,
        "Publication",
    ) as publication:
        first = PublicationHistoryRecorder.record(**dependencies)
        second = PublicationHistoryRecorder.record(**dependencies)

    assert first is error
    assert second is None

    assert repository.add.call_count == 2
    assert publication.call_count == 2

    assert (
        dependencies["publication_id_generator"].generate.call_count
        == 2
    )

    assert dependencies["clock"].now.call_count == 2
    dependencies["logger"].error.assert_called_once()


def test_each_successful_operation_generates_new_history_values(
    dependencies,
):
    first_id = object()
    second_id = object()
    first_time = object()
    second_time = object()

    dependencies["publication_id_generator"].generate.side_effect = [
        first_id,
        second_id,
    ]

    dependencies["clock"].now.side_effect = [
        first_time,
        second_time,
    ]

    with patch.object(
        publication_history_recorder,
        "Publication",
    ) as publication:
        assert PublicationHistoryRecorder.record(**dependencies) is None
        assert PublicationHistoryRecorder.record(**dependencies) is None

    first_call, second_call = publication.call_args_list

    assert first_call.kwargs["id"] is first_id
    assert second_call.kwargs["id"] is second_id

    assert first_call.kwargs["published_at"] is first_time
    assert second_call.kwargs["published_at"] is second_time

    dependencies["logger"].error.assert_not_called()
