import sys
from decimal import Decimal
from fractions import Fraction

import pytest

from socialflow.core.http_timeout_validator import (
    validate_http_timeout,
)


@pytest.mark.parametrize(
    "timeout",
    [
        1,
        10,
        0.001,
        0.25,
        1.0,
        10.0,
        120.0,
        sys.float_info.min,
        sys.float_info.max,
        float.fromhex("0x0.0000000000001p-1022"),
    ],
)
def test_accepts_positive_finite_timeout(timeout):
    assert validate_http_timeout(timeout) is None


@pytest.mark.parametrize(
    "timeout",
    [
        0,
        0.0,
        -0.0,
        -1,
        -0.001,
        -sys.float_info.max,
        float("inf"),
        float("-inf"),
        float("nan"),
    ],
)
def test_rejects_invalid_numeric_timeout(timeout):
    with pytest.raises(ValueError) as error:
        validate_http_timeout(timeout)

    assert str(error.value) == (
        "HTTP timeout must be positive and finite."
    )


@pytest.mark.parametrize(
    "timeout",
    [True, False],
)
def test_rejects_boolean_timeout(timeout):
    with pytest.raises(ValueError) as error:
        validate_http_timeout(timeout)

    assert str(error.value) == (
        "HTTP timeout must be positive and finite."
    )


@pytest.mark.parametrize(
    "timeout",
    [
        None,
        "10",
        "",
        b"10",
        [],
        {},
        (),
        object(),
        1 + 0j,
        Decimal("10"),
        Fraction(1, 2),
    ],
)
def test_rejects_unsupported_timeout_types(timeout):
    with pytest.raises(ValueError) as error:
        validate_http_timeout(timeout)

    assert str(error.value) == (
        "HTTP timeout must be positive and finite."
    )


def test_preserves_large_positive_integer_behavior():
    assert validate_http_timeout(10 ** 400) is None


def test_rejects_large_negative_integer():
    with pytest.raises(ValueError) as error:
        validate_http_timeout(-(10 ** 400))

    assert str(error.value) == (
        "HTTP timeout must be positive and finite."
    )


class IntegerTimeout(int):
    pass


class FloatTimeout(float):
    pass


@pytest.mark.parametrize(
    "timeout",
    [
        IntegerTimeout(5),
        FloatTimeout(0.5),
    ],
)
def test_accepts_supported_numeric_subclasses(timeout):
    assert validate_http_timeout(timeout) is None


@pytest.mark.parametrize(
    "timeout",
    [
        IntegerTimeout(0),
        FloatTimeout(-0.5),
        FloatTimeout(float("nan")),
        FloatTimeout(float("inf")),
    ],
)
def test_rejects_invalid_numeric_subclasses(timeout):
    with pytest.raises(ValueError) as error:
        validate_http_timeout(timeout)

    assert str(error.value) == (
        "HTTP timeout must be positive and finite."
    )
