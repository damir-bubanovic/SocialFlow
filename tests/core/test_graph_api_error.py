import copy
import inspect
import pickle
from dataclasses import asdict, fields, is_dataclass, replace

import pytest

from socialflow.core.graph_api_error import GraphApiError
from socialflow.modules.facebook.api.facebook_api_error import (
    FacebookApiError,
)
from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)


@pytest.fixture(
    params=[
        (GraphApiError, "Graph"),
        (FacebookApiError, "Facebook"),
        (InstagramApiError, "Instagram"),
    ],
    ids=["graph", "facebook", "instagram"],
)
def error_contract(request):
    return request.param


def test_shared_exception_hierarchy(error_contract):
    error_type, _ = error_contract

    assert issubclass(error_type, GraphApiError)
    assert issubclass(error_type, Exception)


def test_constructor_contract(error_contract):
    error_type, _ = error_contract

    parameters = inspect.signature(error_type).parameters

    assert tuple(parameters) == (
        "message",
        "status_code",
        "code",
        "subcode",
        "is_transient",
        "error_type",
    )

    assert parameters["message"].default is inspect.Parameter.empty

    for name in (
        "status_code",
        "code",
        "subcode",
        "error_type",
    ):
        assert parameters[name].default is None

    assert parameters["is_transient"].default is False

    assert all(
        parameter.kind
        is inspect.Parameter.POSITIONAL_OR_KEYWORD
        for parameter in parameters.values()
    )


def test_dataclass_field_contract(error_contract):
    error_type, _ = error_contract

    assert is_dataclass(error_type)

    definitions = fields(error_type)

    assert tuple(field.name for field in definitions) == (
        "message",
        "status_code",
        "code",
        "subcode",
        "is_transient",
        "error_type",
    )

    assert {
        field.name
        for field in definitions
        if not field.repr
    } == {"message", "error_type"}

    assert all(field.init for field in definitions)
    assert all(field.compare for field in definitions)


def test_default_field_values(error_contract):
    error_type, _ = error_contract

    error = error_type("  Failure  ")

    assert asdict(error) == {
        "message": "Failure",
        "status_code": None,
        "code": None,
        "subcode": None,
        "is_transient": False,
        "error_type": None,
    }


def test_structured_fields_and_safe_formatting(error_contract):
    error_type, provider = error_contract

    error = error_type(
        message="private-message",
        status_code=403,
        code=190,
        subcode=463,
        is_transient=True,
        error_type="private-type",
    )

    assert str(error) == (
        f" ({provider} API request failed, "
        "HTTP 403, code 190, subcode 463)."
    )

    assert error.message == "private-message"
    assert error.error_type == "private-type"

    for representation in (str(error), repr(error)):
        assert "private-message" not in representation
        assert "private-type" not in representation

    assert repr(error).startswith(
        f"{error_type.__name__}("
    )


@pytest.mark.parametrize(
    "kwargs, message_suffix",
    [
        (
            {"message": ""},
            "error message must be non-empty.",
        ),
        (
            {"message": "   "},
            "error message must be non-empty.",
        ),
        (
            {"message": None},
            "error message must be non-empty.",
        ),
        (
            {"message": 123},
            "error message must be non-empty.",
        ),
        (
            {"status_code": True},
            "status_code must be an integer.",
        ),
        (
            {"status_code": "400"},
            "status_code must be an integer.",
        ),
        (
            {"code": False},
            "code must be an integer.",
        ),
        (
            {"code": 1.0},
            "code must be an integer.",
        ),
        (
            {"subcode": True},
            "subcode must be an integer.",
        ),
        (
            {"subcode": "10"},
            "subcode must be an integer.",
        ),
        (
            {"is_transient": 1},
            "is_transient must be a boolean.",
        ),
        (
            {"is_transient": None},
            "is_transient must be a boolean.",
        ),
        (
            {"error_type": 123},
            "error type must be a string or None.",
        ),
    ],
)
def test_preserves_validation_messages(
    error_contract,
    kwargs,
    message_suffix,
):
    error_type, provider = error_contract

    arguments = {"message": "Failure"}
    arguments.update(kwargs)

    with pytest.raises(ValueError) as caught:
        error_type(**arguments)

    assert str(caught.value) == (
        f"{provider} API {message_suffix}"
    )


def test_validation_precedence(error_contract):
    error_type, provider = error_contract

    with pytest.raises(ValueError) as caught:
        error_type(
            message="",
            status_code=True,
            code=False,
            is_transient=1,
            error_type=123,
        )

    assert str(caught.value) == (
        f"{provider} API error message must be non-empty."
    )


def test_exception_polymorphism(error_contract):
    error_type, _ = error_contract

    error = error_type("Failure")

    with pytest.raises(GraphApiError) as caught:
        raise error

    assert caught.value is error
    assert type(caught.value) is error_type


def test_equality_and_dataclass_replacement(error_contract):
    error_type, _ = error_contract

    original = error_type("Failure", code=190)

    assert original == error_type("Failure", code=190)
    assert original != error_type("Failure", code=200)

    updated = replace(
        original,
        code=200,
        is_transient=True,
    )

    assert type(updated) is error_type
    assert updated.code == 200
    assert updated.is_transient is True
    assert original.code == 190
    assert original.is_transient is False


def test_exception_args_preserved(error_contract):
    error_type, _ = error_contract

    positional = error_type("  Failure  ", 403, 190)
    keyword = error_type(message="Failure", code=190)

    assert positional.args == ("  Failure  ", 403, 190)
    assert positional.message == "Failure"
    assert keyword.args == ()


@pytest.mark.parametrize(
    "clone",
    [
        copy.copy,
        copy.deepcopy,
        pytest.param(
            lambda error: pickle.loads(pickle.dumps(error)),
            id="pickle",
        ),
    ],
)
def test_positional_serialization_compatibility(
    error_contract,
    clone,
):
    error_type, _ = error_contract

    original = error_type(
        "Failure",
        403,
        190,
        463,
        True,
        "private-type",
    )

    restored = clone(original)

    assert restored is not original
    assert type(restored) is error_type
    assert asdict(restored) == asdict(original)
    assert restored.args == original.args
    assert str(restored) == str(original)
    assert repr(restored) == repr(original)


def test_traceback_chaining_and_notes(error_contract):
    error_type, _ = error_contract

    error = error_type("Failure")
    cause = RuntimeError("Underlying failure")

    with pytest.raises(error_type) as caught:
        raise error from cause

    assert caught.value is error
    assert error.__cause__ is cause
    assert error.__suppress_context__ is True
    assert error.__traceback__ is not None

    error.__traceback__ = None
    error.__context__ = cause
    error.add_note("Diagnostic note")

    assert error.__traceback__ is None
    assert error.__context__ is cause
    assert error.__notes__ == ["Diagnostic note"]


def test_provider_exceptions_remain_distinct():
    assert not issubclass(
        FacebookApiError,
        InstagramApiError,
    )

    assert not issubclass(
        InstagramApiError,
        FacebookApiError,
    )

    facebook = FacebookApiError("Failure")
    instagram = InstagramApiError("Failure")

    assert facebook != instagram
    assert facebook != GraphApiError("Failure")
    assert instagram != GraphApiError("Failure")


@pytest.mark.parametrize(
    "raised_type, unrelated_type",
    [
        (FacebookApiError, InstagramApiError),
        (InstagramApiError, FacebookApiError),
    ],
)
def test_provider_specific_exception_catching(
    raised_type,
    unrelated_type,
):
    error = raised_type("Failure")

    try:
        raise error
    except unrelated_type:
        pytest.fail("Incorrect provider exception caught")
    except GraphApiError as caught:
        assert caught is error
