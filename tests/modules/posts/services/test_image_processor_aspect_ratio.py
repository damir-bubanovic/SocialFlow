"""Image processor aspect ratio tests."""

from pathlib import Path
import pytest
from PIL import Image
from socialflow.modules.posts.services.image_processor import (
    ImageDimensions,
    ImageProcessor,
)
from socialflow.modules.posts.models.image_attachment import ImageAttachment

from tests.modules.posts.services.image_test_helpers import create_test_image


def test_aspect_ratio_for_square_image() -> None:
    dimensions = ImageDimensions(
        width=1000,
        height=1000,
    )

    result = ImageProcessor.aspect_ratio(dimensions)

    assert result == 1.0


def test_aspect_ratio_for_portrait_image() -> None:
    dimensions = ImageDimensions(
        width=800,
        height=1000,
    )

    result = ImageProcessor.aspect_ratio(dimensions)

    assert result == 0.8


def test_aspect_ratio_for_landscape_image() -> None:
    dimensions = ImageDimensions(
        width=1910,
        height=1000,
    )

    result = ImageProcessor.aspect_ratio(dimensions)

    assert result == 1.91


def test_aspect_ratio_is_allowed_inside_limits() -> None:
    dimensions = ImageDimensions(
        width=1080,
        height=1080,
    )

    assert ImageProcessor.aspect_ratio_is_allowed(
        dimensions,
        minimum=0.8,
        maximum=1.91,
    )


def test_aspect_ratio_is_not_allowed_below_minimum() -> None:
    dimensions = ImageDimensions(
        width=600,
        height=1000,
    )

    assert not ImageProcessor.aspect_ratio_is_allowed(
        dimensions,
        minimum=0.8,
        maximum=1.91,
    )


def test_aspect_ratio_is_not_allowed_above_maximum() -> None:
    dimensions = ImageDimensions(
        width=2000,
        height=1000,
    )

    assert not ImageProcessor.aspect_ratio_is_allowed(
        dimensions,
        minimum=0.8,
        maximum=1.91,
    )


def test_aspect_ratio_is_allowed_without_limits() -> None:
    dimensions = ImageDimensions(
        width=3000,
        height=500,
    )

    assert ImageProcessor.aspect_ratio_is_allowed(
        dimensions,
        minimum=None,
        maximum=None,
    )


def test_aspect_ratio_dimensions_expand_narrow_image() -> None:
    source = ImageDimensions(
        width=600,
        height=1000,
    )

    result = ImageProcessor.calculate_aspect_ratio_dimensions(
        source,
        minimum=0.8,
        maximum=1.91,
    )

    assert result == ImageDimensions(
        width=800,
        height=1000,
    )


def test_aspect_ratio_dimensions_expand_short_image() -> None:
    source = ImageDimensions(
        width=2000,
        height=1000,
    )

    result = ImageProcessor.calculate_aspect_ratio_dimensions(
        source,
        minimum=0.8,
        maximum=1.5,
    )

    assert result == ImageDimensions(
        width=2000,
        height=1334,
    )

    assert ImageProcessor.aspect_ratio_is_allowed(
        result,
        minimum=0.8,
        maximum=1.5,
    )


def test_aspect_ratio_dimensions_keep_allowed_image() -> None:
    source = ImageDimensions(
        width=1080,
        height=1080,
    )

    result = ImageProcessor.calculate_aspect_ratio_dimensions(
        source,
        minimum=0.8,
        maximum=1.91,
    )

    assert result == source


def test_aspect_ratio_dimensions_work_without_limits() -> None:
    source = ImageDimensions(
        width=2400,
        height=800,
    )

    result = ImageProcessor.calculate_aspect_ratio_dimensions(
        source,
        minimum=None,
        maximum=None,
    )

    assert result == source


@pytest.mark.parametrize(
    ("source", "minimum", "maximum", "expected"),
    [
        (
            ImageDimensions(width=2, height=4),
            0.8,
            None,
            ImageDimensions(width=4, height=4),
        ),
        (
            ImageDimensions(width=4, height=2),
            None,
            1.91,
            ImageDimensions(width=4, height=3),
        ),
        (
            ImageDimensions(width=2, height=3),
            0.8,
            1.91,
            ImageDimensions(width=3, height=3),
        ),
        (
            ImageDimensions(width=2000, height=1000),
            0.8,
            1.5,
            ImageDimensions(width=2000, height=1334),
        ),
    ],
)
def test_aspect_ratio_dimensions_round_outward(
    source: ImageDimensions,
    minimum: float | None,
    maximum: float | None,
    expected: ImageDimensions,
) -> None:
    result = ImageProcessor.calculate_aspect_ratio_dimensions(
        source,
        minimum=minimum,
        maximum=maximum,
    )

    assert result == expected
    assert result.width >= source.width
    assert result.height >= source.height

    assert ImageProcessor.aspect_ratio_is_allowed(
        result,
        minimum=minimum,
        maximum=maximum,
    )


@pytest.mark.parametrize(
    ("source_size", "expected_size"),
    [
        ((10000, 1), (100, 1)),
        ((1, 10000), (1, 100)),
    ],
)
def test_process_handles_extreme_aspect_ratio(
    tmp_path: Path,
    source_size: tuple[int, int],
    expected_size: tuple[int, int],
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "processed.png"

    create_test_image(
        source_path,
        source_size,
    )

    original_content = source_path.read_bytes()

    result = ImageProcessor.process(
        attachment=ImageAttachment(path=source_path),
        maximum=ImageDimensions(
            width=100,
            height=100,
        ),
        output_path=output_path,
        output_format="PNG",
    )

    assert result == output_path
    assert output_path.is_file()
    assert source_path.read_bytes() == original_content

    with Image.open(output_path) as processed:
        assert processed.size == expected_size
        assert processed.format == "PNG"


@pytest.mark.parametrize(
    (
        "source_size",
        "maximum_size",
        "minimum_ratio",
        "maximum_ratio",
    ),
    [
        (
            (1500, 1000),
            (101, 101),
            None,
            1.5,
        ),
        (
            (800, 1000),
            (103, 103),
            0.8,
            None,
        ),
        (
            (2000, 1000),
            (101, 101),
            0.8,
            1.5,
        ),
        (
            (500, 1000),
            (103, 103),
            0.8,
            1.5,
        ),
        (
            (1500, 1000),
            (100, 100),
            None,
            1.5,
        ),
        (
            (800, 1000),
            (100, 100),
            0.8,
            None,
        ),
    ],
)
def test_process_preserves_final_aspect_ratio_limits(
    tmp_path: Path,
    source_size: tuple[int, int],
    maximum_size: tuple[int, int],
    minimum_ratio: float | None,
    maximum_ratio: float | None,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "processed.png"

    create_test_image(
        source_path,
        source_size,
    )

    original_content = source_path.read_bytes()

    maximum = ImageDimensions(
        width=maximum_size[0],
        height=maximum_size[1],
    )

    result = ImageProcessor.process(
        attachment=ImageAttachment(path=source_path),
        maximum=maximum,
        output_path=output_path,
        output_format="PNG",
        minimum_aspect_ratio=minimum_ratio,
        maximum_aspect_ratio=maximum_ratio,
    )

    assert result == output_path
    assert output_path.is_file()
    assert source_path.read_bytes() == original_content

    with Image.open(output_path) as processed:
        dimensions = ImageDimensions(
            width=processed.width,
            height=processed.height,
        )

        assert 1 <= dimensions.width <= maximum.width
        assert 1 <= dimensions.height <= maximum.height

        assert ImageProcessor.aspect_ratio_is_allowed(
            dimensions,
            minimum=minimum_ratio,
            maximum=maximum_ratio,
        )

        assert processed.mode == "RGB"
        assert processed.format == "PNG"


@pytest.mark.parametrize(
    ("minimum_ratio", "maximum_ratio"),
    [
        (0.0, None),
        (-1.0, None),
        (float("nan"), None),
        (float("inf"), None),
        (float("-inf"), None),
        (None, 0.0),
        (None, -1.0),
        (None, float("nan")),
        (None, float("inf")),
        (None, float("-inf")),
        (2.0, 1.0),
    ],
)
def test_process_rejects_invalid_aspect_ratio_limits(
    tmp_path: Path,
    minimum_ratio: float | None,
    maximum_ratio: float | None,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "processed.png"

    create_test_image(source_path, (100, 100))

    original_content = source_path.read_bytes()

    with pytest.raises(ValueError):
        ImageProcessor.process(
            attachment=ImageAttachment(path=source_path),
            maximum=ImageDimensions(
                width=100,
                height=100,
            ),
            output_path=output_path,
            output_format="PNG",
            minimum_aspect_ratio=minimum_ratio,
            maximum_aspect_ratio=maximum_ratio,
        )

    assert not output_path.exists()
    assert source_path.read_bytes() == original_content


@pytest.mark.parametrize(
    (
        "maximum_size",
        "minimum_ratio",
        "maximum_ratio",
    ),
    [
        ((1, 1), 2.0, None),
        ((1, 1), None, 0.5),
        ((2, 2), 1.4, 1.6),
        ((2, 2), 0.6, 0.7),
    ],
)
def test_process_rejects_impossible_aspect_ratio_limits(
    tmp_path: Path,
    maximum_size: tuple[int, int],
    minimum_ratio: float | None,
    maximum_ratio: float | None,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "processed.png"

    create_test_image(source_path, (100, 100))

    original_content = source_path.read_bytes()

    with pytest.raises(ValueError):
        ImageProcessor.process(
            attachment=ImageAttachment(path=source_path),
            maximum=ImageDimensions(
                width=maximum_size[0],
                height=maximum_size[1],
            ),
            output_path=output_path,
            output_format="PNG",
            minimum_aspect_ratio=minimum_ratio,
            maximum_aspect_ratio=maximum_ratio,
        )

    assert not output_path.exists()
    assert source_path.read_bytes() == original_content


@pytest.mark.parametrize(
    (
        "source_size",
        "maximum_size",
        "required_ratio",
    ),
    [
        ((100, 100), (5, 5), 1.5),
        ((100, 100), (5, 5), 0.75),
        ((200, 100), (5, 5), 1.5),
        ((100, 200), (5, 5), 0.75),
        ((100, 100), (1, 1), 1.0),
    ],
)
def test_process_accepts_feasible_exact_aspect_ratio(
    tmp_path: Path,
    source_size: tuple[int, int],
    maximum_size: tuple[int, int],
    required_ratio: float,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "processed.png"

    create_test_image(source_path, source_size)

    original_content = source_path.read_bytes()

    maximum = ImageDimensions(
        width=maximum_size[0],
        height=maximum_size[1],
    )

    result = ImageProcessor.process(
        attachment=ImageAttachment(path=source_path),
        maximum=maximum,
        output_path=output_path,
        output_format="PNG",
        minimum_aspect_ratio=required_ratio,
        maximum_aspect_ratio=required_ratio,
    )

    assert result == output_path
    assert output_path.is_file()
    assert source_path.read_bytes() == original_content

    with Image.open(output_path) as processed:
        dimensions = ImageDimensions(
            width=processed.width,
            height=processed.height,
        )

        assert 1 <= dimensions.width <= maximum.width
        assert 1 <= dimensions.height <= maximum.height

        assert ImageProcessor.aspect_ratio_is_allowed(
            dimensions,
            minimum=required_ratio,
            maximum=required_ratio,
        )

        assert processed.mode == "RGB"
        assert processed.format == "PNG"


@pytest.mark.parametrize(
    (
        "minimum_ratio",
        "maximum_ratio",
        "maximum_size",
    ),
    [
        (1000.0, None, (1000, 100)),
        (None, 0.001, (100, 1000)),
        (100.0, None, (100, 100)),
        (None, 0.01, (100, 100)),
    ],
)
def test_process_avoids_excessive_intermediate_padding(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    minimum_ratio: float | None,
    maximum_ratio: float | None,
    maximum_size: tuple[int, int],
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "processed.png"

    create_test_image(source_path, (100, 100))

    original_content = source_path.read_bytes()

    maximum = ImageDimensions(
        width=maximum_size[0],
        height=maximum_size[1],
    )

    original_pad = ImageProcessor.pad_to_dimensions

    padding_calls: list[ImageDimensions] = []

    def guarded_pad(
        image: Image.Image,
        target: ImageDimensions,
    ) -> Image.Image:
        padding_calls.append(target)

        assert target.width <= maximum.width, (
            "Intermediate padding exceeds maximum width."
        )

        assert target.height <= maximum.height, (
            "Intermediate padding exceeds maximum height."
        )

        return original_pad(image, target)

    monkeypatch.setattr(
        ImageProcessor,
        "pad_to_dimensions",
        staticmethod(guarded_pad),
    )

    result = ImageProcessor.process(
        attachment=ImageAttachment(path=source_path),
        maximum=maximum,
        output_path=output_path,
        output_format="PNG",
        minimum_aspect_ratio=minimum_ratio,
        maximum_aspect_ratio=maximum_ratio,
    )

    assert result == output_path
    assert output_path.is_file()
    assert source_path.read_bytes() == original_content

    with Image.open(output_path) as processed:
        dimensions = ImageDimensions(
            width=processed.width,
            height=processed.height,
        )

        assert 1 <= dimensions.width <= maximum.width
        assert 1 <= dimensions.height <= maximum.height

        assert ImageProcessor.aspect_ratio_is_allowed(
            dimensions,
            minimum=minimum_ratio,
            maximum=maximum_ratio,
        )

        assert processed.mode == "RGB"
        assert processed.format == "PNG"

    assert padding_calls


@pytest.mark.parametrize(
    ("minimum_ratio", "maximum_ratio"),
    [
        (0.0, None),
        (-1.0, None),
        (float("nan"), None),
        (float("inf"), None),
        (float("-inf"), None),
        (None, 0.0),
        (None, -1.0),
        (None, float("nan")),
        (None, float("inf")),
        (None, float("-inf")),
        (2.0, 1.0),
    ],
)
@pytest.mark.parametrize(
    "helper_name",
    [
        "aspect_ratio_is_allowed",
        "calculate_aspect_ratio_dimensions",
    ],
)
def test_aspect_ratio_helpers_reject_invalid_limits(
    helper_name: str,
    minimum_ratio: float | None,
    maximum_ratio: float | None,
) -> None:
    dimensions = ImageDimensions(
        width=100,
        height=100,
    )

    helper = getattr(
        ImageProcessor,
        helper_name,
    )

    with pytest.raises(ValueError):
        helper(
            dimensions,
            minimum=minimum_ratio,
            maximum=maximum_ratio,
        )


@pytest.mark.parametrize(
    (
        "minimum_ratio",
        "maximum_ratio",
        "expected_allowed",
        "expected_dimensions",
    ),
    [
        (None, None, True, (100, 100)),
        (0.5, None, True, (100, 100)),
        (None, 2.0, True, (100, 100)),
        (0.5, 2.0, True, (100, 100)),
        (1.0, 1.0, True, (100, 100)),
        (1.5, None, False, (150, 100)),
        (None, 0.5, False, (100, 200)),
        (1.5, 2.0, False, (150, 100)),
        (0.25, 0.5, False, (100, 200)),
    ],
)
def test_aspect_ratio_helpers_preserve_valid_behavior(
    minimum_ratio: float | None,
    maximum_ratio: float | None,
    expected_allowed: bool,
    expected_dimensions: tuple[int, int],
) -> None:
    dimensions = ImageDimensions(
        width=100,
        height=100,
    )

    allowed = ImageProcessor.aspect_ratio_is_allowed(
        dimensions,
        minimum=minimum_ratio,
        maximum=maximum_ratio,
    )

    corrected = (
        ImageProcessor.calculate_aspect_ratio_dimensions(
            dimensions,
            minimum=minimum_ratio,
            maximum=maximum_ratio,
        )
    )

    assert allowed is expected_allowed

    assert corrected == ImageDimensions(
        width=expected_dimensions[0],
        height=expected_dimensions[1],
    )

    assert ImageProcessor.aspect_ratio_is_allowed(
        corrected,
        minimum=minimum_ratio,
        maximum=maximum_ratio,
    )


@pytest.mark.parametrize(
    ("minimum_ratio", "maximum_ratio"),
    [
        (1e308, None),
        (None, 1e-308),
        (1e300, None),
        (None, 1e-300),
    ],
)
def test_process_rejects_extreme_impossible_aspect_ratios(
    tmp_path: Path,
    minimum_ratio: float | None,
    maximum_ratio: float | None,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "processed.png"

    create_test_image(source_path, (100, 100))

    original_content = source_path.read_bytes()

    with pytest.raises(ValueError):
        ImageProcessor.process(
            attachment=ImageAttachment(
                path=source_path,
            ),
            maximum=ImageDimensions(
                width=100,
                height=100,
            ),
            output_path=output_path,
            output_format="PNG",
            minimum_aspect_ratio=minimum_ratio,
            maximum_aspect_ratio=maximum_ratio,
        )

    assert not output_path.exists()
    assert source_path.read_bytes() == original_content


@pytest.mark.parametrize(
    ("minimum_ratio", "maximum_ratio"),
    [
        (1e-308, None),
        (None, 1e308),
        (1e-308, 1e308),
        (1e-300, 1e300),
    ],
)
def test_process_accepts_extreme_nonrestrictive_aspect_ratios(
    tmp_path: Path,
    minimum_ratio: float | None,
    maximum_ratio: float | None,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "processed.png"

    create_test_image(source_path, (100, 100))

    original_content = source_path.read_bytes()

    result = ImageProcessor.process(
        attachment=ImageAttachment(
            path=source_path,
        ),
        maximum=ImageDimensions(
            width=100,
            height=100,
        ),
        output_path=output_path,
        output_format="PNG",
        minimum_aspect_ratio=minimum_ratio,
        maximum_aspect_ratio=maximum_ratio,
    )

    assert result == output_path
    assert output_path.is_file()
    assert source_path.read_bytes() == original_content

    with Image.open(output_path) as processed:
        assert processed.size == (100, 100)
        assert processed.mode == "RGB"
        assert processed.format == "PNG"


@pytest.mark.parametrize(
    ("minimum_ratio", "maximum_ratio"),
    [
        (1e308, None),
        (None, 1e-308),
        (1.7e308, None),
        (None, 1e-309),
    ],
)
def test_calculate_aspect_ratio_dimensions_rejects_arithmetic_overflow(
    minimum_ratio: float | None,
    maximum_ratio: float | None,
) -> None:
    source = ImageDimensions(
        width=100,
        height=100,
    )

    with pytest.raises(ValueError):
        ImageProcessor.calculate_aspect_ratio_dimensions(
            source,
            minimum=minimum_ratio,
            maximum=maximum_ratio,
        )

    assert source.width == 100
    assert source.height == 100


@pytest.mark.parametrize(
    ("minimum_ratio", "maximum_ratio"),
    [
        (1e-308, None),
        (None, 1e308),
        (1e-308, 1e308),
        (1e-300, 1e300),
    ],
)
def test_calculate_aspect_ratio_dimensions_accepts_extreme_nonrestrictive_limits(
    minimum_ratio: float | None,
    maximum_ratio: float | None,
) -> None:
    source = ImageDimensions(
        width=100,
        height=100,
    )

    result = ImageProcessor.calculate_aspect_ratio_dimensions(
        source,
        minimum=minimum_ratio,
        maximum=maximum_ratio,
    )

    assert result == source
    assert result.width == 100
    assert result.height == 100


@pytest.mark.parametrize(
    ("minimum_ratio", "maximum_ratio", "expected_size"),
    [
        (
            1e100,
            None,
            (10**100, 1),
        ),
        (
            None,
            1e-100,
            (1, 10**100),
        ),
    ],
)
def test_calculate_aspect_ratio_dimensions_accepts_large_finite_results(
    minimum_ratio: float | None,
    maximum_ratio: float | None,
    expected_size: tuple[int, int],
) -> None:
    source = ImageDimensions(
        width=1,
        height=1,
    )

    result = ImageProcessor.calculate_aspect_ratio_dimensions(
        source,
        minimum=minimum_ratio,
        maximum=maximum_ratio,
    )

    assert result.width > 0
    assert result.height > 0

    assert result.width == pytest.approx(
        expected_size[0],
    )

    assert result.height == pytest.approx(
        expected_size[1],
    )
