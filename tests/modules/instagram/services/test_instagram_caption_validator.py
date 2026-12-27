import pytest

from socialflow.modules.instagram.services.instagram_caption_validator import (
    MAX_INSTAGRAM_CAPTION_LENGTH,
    validate_instagram_caption,
)


def test_instagram_caption_limit():
    assert MAX_INSTAGRAM_CAPTION_LENGTH == 2200


@pytest.mark.parametrize(
    "caption",
    [
        "",
        "Hello Instagram",
        "Čćžšđ",
        "• First\n• Second",
        "a" * 2199,
        "a" * 2200,
        "č" * 2200,
    ],
)
def test_accept_valid_caption(caption):
    validate_instagram_caption(caption)


@pytest.mark.parametrize(
    "caption",
    [
        "a" * 2201,
        "č" * 2201,
        "a" * 5000,
    ],
)
def test_reject_oversized_caption(caption):
    with pytest.raises(
        ValueError,
        match="maximum of 2200 characters",
    ):
        validate_instagram_caption(caption)


@pytest.mark.parametrize(
    "caption",
    [None, 123, True, b"caption", [], {}],
)
def test_reject_invalid_caption_type(caption):
    with pytest.raises(
        ValueError,
        match="caption must be a string",
    ):
        validate_instagram_caption(caption)