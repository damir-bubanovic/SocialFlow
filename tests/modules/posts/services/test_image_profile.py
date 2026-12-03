from typing import cast

import pytest

from socialflow.modules.posts.services.image_processor import ImageDimensions
from socialflow.modules.posts.services.image_profile import ImageProfile


def test_image_profile_contains_processing_requirements() -> None:
    dimensions = ImageDimensions(
        width=1080,
        height=1350,
    )

    profile = ImageProfile(
        maximum_dimensions=dimensions,
        output_format="JPEG",
    )

    assert profile.maximum_dimensions == dimensions
    assert profile.output_format == "JPEG"


def test_image_profile_rejects_unsupported_output_format() -> None:
    with pytest.raises(
        ValueError,
        match="Unsupported output image format",
    ):
        ImageProfile(
            maximum_dimensions=ImageDimensions(
                width=1080,
                height=1080,
            ),
            output_format="BMP",
        )

def test_image_profile_can_contain_aspect_ratio_limits() -> None:
    profile = ImageProfile(
        maximum_dimensions=ImageDimensions(
            width=1080,
            height=1350,
        ),
        output_format="JPEG",
        minimum_aspect_ratio=0.8,
        maximum_aspect_ratio=1.91,
    )

    assert profile.minimum_aspect_ratio == 0.8
    assert profile.maximum_aspect_ratio == 1.91


def test_image_profile_rejects_non_positive_minimum_aspect_ratio() -> None:
    with pytest.raises(
        ValueError,
        match="Minimum aspect ratio must be greater than zero",
    ):
        ImageProfile(
            maximum_dimensions=ImageDimensions(
                width=1080,
                height=1350,
            ),
            output_format="JPEG",
            minimum_aspect_ratio=0,
        )


def test_image_profile_rejects_non_positive_maximum_aspect_ratio() -> None:
    with pytest.raises(
        ValueError,
        match="Maximum aspect ratio must be greater than zero",
    ):
        ImageProfile(
            maximum_dimensions=ImageDimensions(
                width=1080,
                height=1350,
            ),
            output_format="JPEG",
            maximum_aspect_ratio=0,
        )


def test_image_profile_rejects_reversed_aspect_ratio_limits() -> None:
    with pytest.raises(
        ValueError,
        match="Minimum aspect ratio cannot exceed maximum aspect ratio",
    ):
        ImageProfile(
            maximum_dimensions=ImageDimensions(
                width=1080,
                height=1350,
            ),
            output_format="JPEG",
            minimum_aspect_ratio=1.91,
            maximum_aspect_ratio=0.8,
        )

@pytest.mark.parametrize(
    "dimensions",
    [
        None,
        "",
        "1080x1350",
        (1080, 1350),
        {"width": 1080, "height": 1350},
        1080,
        True,
        object(),
    ],
)
def test_image_profile_rejects_invalid_maximum_dimensions(
    dimensions: object,
) -> None:
    with pytest.raises(
        TypeError,
        match="ImageDimensions",
    ):
        ImageProfile(
            maximum_dimensions=cast(ImageDimensions, dimensions),
            output_format="JPEG",
        )


def test_image_profile_accepts_valid_maximum_dimensions() -> None:
    dimensions = ImageDimensions(
        width=1080,
        height=1350,
    )

    profile = ImageProfile(
        maximum_dimensions=dimensions,
        output_format="JPEG",
    )

    assert profile.maximum_dimensions is dimensions

@pytest.mark.parametrize(
    "field",
    [
        "minimum_aspect_ratio",
        "maximum_aspect_ratio",
    ],
)
@pytest.mark.parametrize(
    "value",
    [
        "",
        "1.5",
        True,
        False,
        [],
        {},
        object(),
    ],
)
def test_image_profile_rejects_invalid_aspect_ratio_type(
    field: str,
    value: object,
) -> None:
    with pytest.raises(
        TypeError,
        match="Aspect ratio must be a number",
    ):
        ImageProfile(
            maximum_dimensions=ImageDimensions(
                width=1080,
                height=1350,
            ),
            output_format="JPEG",
            minimum_aspect_ratio=(
                cast(float, value)
                if field == "minimum_aspect_ratio"
                else None
            ),
            maximum_aspect_ratio=(
                cast(float, value)
                if field == "maximum_aspect_ratio"
                else None
            ),
        )


@pytest.mark.parametrize(
    "field",
    [
        "minimum_aspect_ratio",
        "maximum_aspect_ratio",
    ],
)
@pytest.mark.parametrize(
    "value",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_image_profile_rejects_nonfinite_aspect_ratio(
    field: str,
    value: float,
) -> None:
    with pytest.raises(
        ValueError,
        match="Aspect ratio must be finite",
    ):
        ImageProfile(
            maximum_dimensions=ImageDimensions(
                width=1080,
                height=1350,
            ),
            output_format="JPEG",
            minimum_aspect_ratio=(
                value
                if field == "minimum_aspect_ratio"
                else None
            ),
            maximum_aspect_ratio=(
                value
                if field == "maximum_aspect_ratio"
                else None
            ),
        )


@pytest.mark.parametrize(
    ("minimum", "maximum"),
    [
        (None, None),
        (0.8, None),
        (None, 1.91),
        (0.8, 1.91),
        (1.0, 1.0),
        (1, 2),
    ],
)
def test_image_profile_accepts_valid_aspect_ratios(
    minimum: float | None,
    maximum: float | None,
) -> None:
    profile = ImageProfile(
        maximum_dimensions=ImageDimensions(
            width=1080,
            height=1350,
        ),
        output_format="JPEG",
        minimum_aspect_ratio=minimum,
        maximum_aspect_ratio=maximum,
    )

    assert profile.minimum_aspect_ratio == minimum
    assert profile.maximum_aspect_ratio == maximum

@pytest.mark.parametrize(
    "value",
    [
        None,
        123,
        True,
        False,
        b"JPEG",
        [],
        {},
        object(),
    ],
)
def test_image_profile_rejects_invalid_output_format_type(
    value: object,
) -> None:
    with pytest.raises(
        TypeError,
        match="Output image format must be a string",
    ):
        ImageProfile(
            maximum_dimensions=ImageDimensions(
                width=1080,
                height=1350,
            ),
            output_format=cast(str, value),
        )


@pytest.mark.parametrize(
    "output_format",
    [
        "",
        " ",
        "jpeg",
        "png",
        "webp",
        "JPG",
        "GIF",
        "BMP",
        "TIFF",
        " JPEG ",
    ],
)
def test_image_profile_rejects_unsupported_output_format(
    output_format: str,
) -> None:
    with pytest.raises(
        ValueError,
        match="Unsupported output image format",
    ):
        ImageProfile(
            maximum_dimensions=ImageDimensions(
                width=1080,
                height=1350,
            ),
            output_format=output_format,
        )


@pytest.mark.parametrize(
    "output_format",
    ["JPEG", "PNG", "WEBP"],
)
def test_image_profile_accepts_supported_output_format(
    output_format: str,
) -> None:
    profile = ImageProfile(
        maximum_dimensions=ImageDimensions(
            width=1080,
            height=1350,
        ),
        output_format=output_format,
    )

    assert profile.output_format == output_format


@pytest.mark.parametrize(
    "field",
    [
        "minimum_aspect_ratio",
        "maximum_aspect_ratio",
    ],
)
def test_image_profile_rejects_unrepresentable_aspect_ratio(
    field: str,
) -> None:
    value = 10 ** 400

    with pytest.raises(
        ValueError,
        match="Aspect ratio must be finite",
    ):
        ImageProfile(
            maximum_dimensions=ImageDimensions(
                width=1080,
                height=1350,
            ),
            output_format="JPEG",
            minimum_aspect_ratio=(
                value
                if field == "minimum_aspect_ratio"
                else None
            ),
            maximum_aspect_ratio=(
                value
                if field == "maximum_aspect_ratio"
                else None
            ),
        )
