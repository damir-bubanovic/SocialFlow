from pathlib import Path
from typing import cast
from typing import NoReturn

import pytest
from PIL import Image

from socialflow.modules.posts.services.image_processor import (
    ImageDimensions,
    ImageProcessor,
)
from socialflow.modules.posts.models.image_attachment import ImageAttachment


def create_test_image(
    path: Path,
    size: tuple[int, int],
) -> None:
    image = Image.new("RGB", size)
    image.save(path)


def test_image_processor_reads_image_dimensions(
    tmp_path: Path,
) -> None:
    path = tmp_path / "image.png"
    create_test_image(path, (1600, 900))

    attachment = ImageAttachment(path=path)

    dimensions = ImageProcessor.dimensions(attachment)

    assert dimensions == ImageDimensions(
        width=1600,
        height=900,
    )


def test_fit_dimensions_scales_landscape_image() -> None:
    source = ImageDimensions(
        width=2000,
        height=1000,
    )
    maximum = ImageDimensions(
        width=1000,
        height=1000,
    )

    result = ImageProcessor.calculate_fit_dimensions(
        source,
        maximum,
    )

    assert result == ImageDimensions(
        width=1000,
        height=500,
    )


def test_fit_dimensions_scales_portrait_image() -> None:
    source = ImageDimensions(
        width=1000,
        height=2000,
    )
    maximum = ImageDimensions(
        width=1000,
        height=1000,
    )

    result = ImageProcessor.calculate_fit_dimensions(
        source,
        maximum,
    )

    assert result == ImageDimensions(
        width=500,
        height=1000,
    )


def test_fit_dimensions_does_not_enlarge_small_image() -> None:
    source = ImageDimensions(
        width=600,
        height=400,
    )
    maximum = ImageDimensions(
        width=1000,
        height=1000,
    )

    result = ImageProcessor.calculate_fit_dimensions(
        source,
        maximum,
    )

    assert result == source

def test_image_dimensions_reject_zero_width() -> None:
    with pytest.raises(
        ValueError,
        match="Image width must be greater than zero",
    ):
        ImageDimensions(
            width=0,
            height=1000,
        )

def test_image_dimensions_reject_zero_height() -> None:
    with pytest.raises(
        ValueError,
        match="Image height must be greater than zero",
    ):
        ImageDimensions(
            width=1000,
            height=0,
        )

def test_image_dimensions_reject_negative_values() -> None:
    with pytest.raises(ValueError):
        ImageDimensions(
            width=-100,
            height=500,
        )

    with pytest.raises(ValueError):
        ImageDimensions(
            width=500,
            height=-100,
        )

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

def test_pad_to_dimensions_expands_image_canvas() -> None:
    image = Image.new(
        "RGB",
        (600, 1000),
    )

    result = ImageProcessor.pad_to_dimensions(
        image,
        ImageDimensions(
            width=800,
            height=1000,
        ),
    )

    assert result.size == (800, 1000)
    assert image.size == (600, 1000)

def test_pad_to_dimensions_centers_original_image() -> None:
    image = Image.new(
        "RGB",
        (600, 1000),
        "black",
    )

    result = ImageProcessor.pad_to_dimensions(
        image,
        ImageDimensions(
            width=800,
            height=1000,
        ),
    )

    assert result.getpixel((0, 500)) == (255, 255, 255)
    assert result.getpixel((100, 500)) == (0, 0, 0)
    assert result.getpixel((799, 500)) == (255, 255, 255)

def test_pad_to_dimensions_copies_image_when_size_matches() -> None:
    image = Image.new(
        "RGB",
        (800, 1000),
    )

    result = ImageProcessor.pad_to_dimensions(
        image,
        ImageDimensions(
            width=800,
            height=1000,
        ),
    )

    assert result.size == image.size
    assert result is not image

def test_pad_to_dimensions_rejects_smaller_target() -> None:
    image = Image.new(
        "RGB",
        (1000, 1000),
    )

    with pytest.raises(
        ValueError,
        match="Target dimensions cannot be smaller",
    ):
        ImageProcessor.pad_to_dimensions(
            image,
            ImageDimensions(
                width=800,
                height=1000,
            ),
        )

def test_process_creates_separate_output_file(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "processed.jpg"

    create_test_image(
        source_path,
        (1600, 900),
    )

    attachment = ImageAttachment(
        path=source_path,
    )

    result = ImageProcessor.process(
        attachment=attachment,
        maximum=ImageDimensions(
            width=1000,
            height=1000,
        ),
        output_path=output_path,
        output_format="JPEG",
    )

    assert result == output_path
    assert output_path.is_file()
    assert source_path.is_file()

def test_process_resizes_image_to_maximum_dimensions(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "processed.jpg"

    create_test_image(
        source_path,
        (2000, 1000),
    )

    attachment = ImageAttachment(
        path=source_path,
    )

    ImageProcessor.process(
        attachment=attachment,
        maximum=ImageDimensions(
            width=1000,
            height=1000,
        ),
        output_path=output_path,
        output_format="JPEG",
    )

    with Image.open(output_path) as result:
        assert result.size == (1000, 500)

def test_process_applies_aspect_ratio_padding_before_resize(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "processed.jpg"

    create_test_image(
        source_path,
        (600, 1000),
    )

    attachment = ImageAttachment(
        path=source_path,
    )

    ImageProcessor.process(
        attachment=attachment,
        maximum=ImageDimensions(
            width=400,
            height=500,
        ),
        output_path=output_path,
        output_format="JPEG",
        minimum_aspect_ratio=0.8,
        maximum_aspect_ratio=1.91,
    )

    with Image.open(output_path) as result:
        assert result.size == (400, 500)

def test_process_does_not_modify_source_image(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "processed.jpg"

    create_test_image(
        source_path,
        (2000, 1000),
    )

    attachment = ImageAttachment(
        path=source_path,
    )

    ImageProcessor.process(
        attachment=attachment,
        maximum=ImageDimensions(
            width=1000,
            height=1000,
        ),
        output_path=output_path,
        output_format="JPEG",
    )

    with Image.open(source_path) as source:
        assert source.size == (2000, 1000)

    with Image.open(output_path) as result:
        assert result.size == (1000, 500)

@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "1080",
        1080.0,
        1.5,
        True,
        False,
        float("nan"),
        float("inf"),
        object(),
    ],
)
def test_image_dimensions_reject_invalid_width(
    value: object,
) -> None:
    with pytest.raises(TypeError, match="Image width must be an integer"):
        ImageDimensions(
            width=cast(int, value),
            height=1080,
        )


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "1080",
        1080.0,
        1.5,
        True,
        False,
        float("nan"),
        float("inf"),
        object(),
    ],
)
def test_image_dimensions_reject_invalid_height(
    value: object,
) -> None:
    with pytest.raises(TypeError, match="Image height must be an integer"):
        ImageDimensions(
            width=1080,
            height=cast(int, value),
        )


@pytest.mark.parametrize(
    ("width", "height"),
    [
        (1, 1),
        (1, 1080),
        (1080, 1),
        (1080, 1350),
        (1920, 1080),
    ],
)
def test_image_dimensions_accept_positive_integers(
    width: int,
    height: int,
) -> None:
    dimensions = ImageDimensions(
        width=width,
        height=height,
    )

    assert dimensions.width == width
    assert dimensions.height == height

@pytest.mark.parametrize(
    ("source", "maximum", "expected"),
    [
        (
            ImageDimensions(width=10000, height=1),
            ImageDimensions(width=100, height=100),
            ImageDimensions(width=100, height=1),
        ),
        (
            ImageDimensions(width=1, height=10000),
            ImageDimensions(width=100, height=100),
            ImageDimensions(width=1, height=100),
        ),
        (
            ImageDimensions(width=10000, height=1),
            ImageDimensions(width=1, height=1),
            ImageDimensions(width=1, height=1),
        ),
        (
            ImageDimensions(width=1, height=10000),
            ImageDimensions(width=1, height=1),
            ImageDimensions(width=1, height=1),
        ),
    ],
)
def test_fit_dimensions_preserves_positive_pixel_dimensions(
    source: ImageDimensions,
    maximum: ImageDimensions,
    expected: ImageDimensions,
) -> None:
    result = ImageProcessor.calculate_fit_dimensions(
        source,
        maximum,
    )

    assert result == expected
    assert 1 <= result.width <= maximum.width
    assert 1 <= result.height <= maximum.height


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
    ("mode", "source_color", "expected_color"),
    [
        (
            "RGBA",
            (255, 0, 0, 0),
            (255, 255, 255),
        ),
        (
            "RGBA",
            (255, 0, 0, 128),
            (255, 127, 127),
        ),
        (
            "RGBA",
            (255, 0, 0, 255),
            (255, 0, 0),
        ),
        (
            "LA",
            (0, 0),
            (255, 255, 255),
        ),
        (
            "LA",
            (0, 128),
            (127, 127, 127),
        ),
        (
            "RGB",
            (20, 40, 60),
            (20, 40, 60),
        ),
    ],
)
@pytest.mark.parametrize("requires_padding", [False, True])
def test_process_composites_transparency_on_white(
    tmp_path: Path,
    mode: str,
    source_color: tuple[int, ...],
    expected_color: tuple[int, int, int],
    requires_padding: bool,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "processed.png"

    with Image.new(
        mode,
        (8, 4),
        source_color,
    ) as source:
        source.save(source_path, format="PNG")

    original_content = source_path.read_bytes()

    result = ImageProcessor.process(
        attachment=ImageAttachment(path=source_path),
        maximum=ImageDimensions(
            width=100,
            height=100,
        ),
        output_path=output_path,
        output_format="PNG",
        maximum_aspect_ratio=(
            1.0 if requires_padding else None
        ),
    )

    assert result == output_path
    assert source_path.read_bytes() == original_content

    with Image.open(output_path) as processed:
        assert processed.mode == "RGB"
        assert processed.format == "PNG"

        if requires_padding:
            assert processed.size == (8, 8)
            assert processed.getpixel((0, 0)) == (
                255,
                255,
                255,
            )
        else:
            assert processed.size == (8, 4)

        assert processed.getpixel(
            (
                processed.width // 2,
                processed.height // 2,
            )
        ) == expected_color


@pytest.mark.parametrize("requires_padding", [False, True])
def test_process_preserves_palette_transparency(
    tmp_path: Path,
    requires_padding: bool,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "processed.png"

    with Image.new("P", (8, 4), 0) as source:
        source.putpalette(
            [255, 0, 0] + [0, 0, 0] * 255
        )

        source.save(
            source_path,
            format="PNG",
            transparency=0,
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
        maximum_aspect_ratio=(
            1.0 if requires_padding else None
        ),
    )

    assert result == output_path
    assert source_path.read_bytes() == original_content

    with Image.open(output_path) as processed:
        assert processed.mode == "RGB"

        assert processed.size == (
            (8, 8) if requires_padding else (8, 4)
        )

        assert processed.getpixel(
            (
                processed.width // 2,
                processed.height // 2,
            )
        ) == (255, 255, 255)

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
    "fail_during_save",
    [False, True],
)
def test_process_closes_owned_intermediate_images(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fail_during_save: bool,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "processed.png"

    create_test_image(source_path, (100, 100))

    original_content = source_path.read_bytes()

    original_convert = Image.Image.convert
    original_resize = Image.Image.resize
    original_pad = ImageProcessor.pad_to_dimensions
    original_close = Image.Image.close

    owned_images: list[Image.Image] = []
    closed_images: list[Image.Image] = []

    def tracked_convert(
        image: Image.Image,
        *args,
        **kwargs,
    ) -> Image.Image:
        result = original_convert(
            image,
            *args,
            **kwargs,
        )

        if result is not image:
            owned_images.append(result)

        return result

    def tracked_resize(
        image: Image.Image,
        *args,
        **kwargs,
    ) -> Image.Image:
        result = original_resize(
            image,
            *args,
            **kwargs,
        )

        if result is not image:
            owned_images.append(result)

        return result

    def tracked_pad(
        image: Image.Image,
        *args,
        **kwargs,
    ) -> Image.Image:
        result = original_pad(
            image,
            *args,
            **kwargs,
        )

        if result is not image:
            owned_images.append(result)

        return result

    def tracked_close(
        image: Image.Image,
    ) -> None:
        closed_images.append(image)
        original_close(image)

    def failing_save(
            _image: Image.Image,
            *_args,
            **_kwargs,
    ) -> None:
        raise OSError("Simulated image save failure.")

    monkeypatch.setattr(
        Image.Image,
        "convert",
        tracked_convert,
    )

    monkeypatch.setattr(
        Image.Image,
        "resize",
        tracked_resize,
    )

    monkeypatch.setattr(
        ImageProcessor,
        "pad_to_dimensions",
        staticmethod(tracked_pad),
    )

    monkeypatch.setattr(
        Image.Image,
        "close",
        tracked_close,
    )

    if fail_during_save:
        monkeypatch.setattr(
            Image.Image,
            "save",
            failing_save,
        )

    def process_image() -> Path:
        return ImageProcessor.process(
            attachment=ImageAttachment(
                path=source_path,
            ),
            maximum=ImageDimensions(
                width=100,
                height=100,
            ),
            output_path=output_path,
            output_format="PNG",
            minimum_aspect_ratio=2.0,
        )

    try:
        if fail_during_save:
            with pytest.raises(
                OSError,
                match="Simulated image save failure",
            ):
                process_image()

            assert not output_path.exists()
        else:
            assert process_image() == output_path
            assert output_path.is_file()

        assert source_path.read_bytes() == original_content

        assert len(owned_images) >= 3

        unclosed_images = [
            image
            for image in owned_images
            if not any(
                image is closed
                for closed in closed_images
            )
        ]

        assert not unclosed_images, (
            f"{len(unclosed_images)} owned intermediate "
            "images were not explicitly closed."
        )

    finally:
        for image in owned_images:
            if not any(
                image is closed
                for closed in closed_images
            ):
                original_close(image)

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
    ("mode", "pixel", "expected_pixel"),
    [
        ("RGB", (255, 0, 0), (255, 0, 0)),
        ("RGBA", (255, 0, 0, 0), (255, 255, 255)),
        ("RGBA", (255, 0, 0, 128), (255, 127, 127)),
        ("RGBA", (255, 0, 0, 255), (255, 0, 0)),
        ("LA", (0, 0), (255, 255, 255)),
        ("LA", (0, 128), (127, 127, 127)),
        ("LA", (0, 255), (0, 0, 0)),
    ],
)
@pytest.mark.parametrize(
    "requires_padding",
    [False, True],
)
def test_pad_to_dimensions_composites_transparency(
    mode: str,
    pixel: tuple[int, ...],
    expected_pixel: tuple[int, int, int],
    requires_padding: bool,
) -> None:
    source = Image.new(
        mode,
        (2, 2),
        pixel,
    )

    try:
        original_content = source.tobytes()

        target_size = (
            (4, 4)
            if requires_padding
            else (2, 2)
        )

        result = ImageProcessor.pad_to_dimensions(
            source,
            ImageDimensions(
                width=target_size[0],
                height=target_size[1],
            ),
        )

        try:
            assert result is not source
            assert result.mode == "RGB"
            assert result.size == target_size

            offset = 1 if requires_padding else 0

            for x in range(2):
                for y in range(2):
                    assert result.getpixel(
                        (x + offset, y + offset)
                    ) == expected_pixel

            if requires_padding:
                assert result.getpixel(
                    (0, 0)
                ) == (255, 255, 255)

                assert result.getpixel(
                    (3, 3)
                ) == (255, 255, 255)

            assert source.mode == mode
            assert source.size == (2, 2)
            assert source.tobytes() == original_content

        finally:
            result.close()

        assert source.tobytes() == original_content

    finally:
        source.close()

@pytest.mark.parametrize(
    "requires_padding",
    [False, True],
)
def test_pad_to_dimensions_preserves_palette_transparency(
    requires_padding: bool,
) -> None:
    source = Image.new(
        "P",
        (2, 2),
        0,
    )

    try:
        source.putpalette(
            [
                255, 0, 0,
                0, 255, 0,
            ] + [0] * 762
        )

        source.putpixel(
            (1, 1),
            1,
        )

        source.info["transparency"] = 0

        original_content = source.tobytes()
        original_palette = source.getpalette()

        target_size = (
            (4, 4)
            if requires_padding
            else (2, 2)
        )

        result = ImageProcessor.pad_to_dimensions(
            source,
            ImageDimensions(
                width=target_size[0],
                height=target_size[1],
            ),
        )

        try:
            assert result is not source
            assert result.mode == "RGB"
            assert result.size == target_size

            offset = 1 if requires_padding else 0

            assert result.getpixel(
                (offset, offset)
            ) == (255, 255, 255)

            assert result.getpixel(
                (offset + 1, offset + 1)
            ) == (0, 255, 0)

            if requires_padding:
                assert result.getpixel(
                    (0, 0)
                ) == (255, 255, 255)

            assert source.mode == "P"
            assert source.size == (2, 2)
            assert source.tobytes() == original_content
            assert source.getpalette() == original_palette
            assert source.info["transparency"] == 0

        finally:
            result.close()

        assert source.tobytes() == original_content

    finally:
        source.close()

@pytest.mark.parametrize(
    "mode",
    ["RGB", "RGBA", "LA", "P"],
)
@pytest.mark.parametrize(
    "target_size",
    [
        (1, 2),
        (2, 1),
        (1, 1),
    ],
)
def test_pad_to_dimensions_preserves_source_on_invalid_target(
    mode: str,
    target_size: tuple[int, int],
) -> None:
    source = Image.new(
        mode,
        (2, 2),
    )

    try:
        original_content = source.tobytes()
        original_pixel = source.getpixel((0, 0))

        with pytest.raises(
            ValueError,
            match="Target dimensions cannot be smaller",
        ):
            ImageProcessor.pad_to_dimensions(
                source,
                ImageDimensions(
                    width=target_size[0],
                    height=target_size[1],
                ),
            )

        assert source.mode == mode
        assert source.size == (2, 2)
        assert source.tobytes() == original_content
        assert source.getpixel((0, 0)) == original_pixel

    finally:
        source.close()

@pytest.mark.parametrize(
    "target_size",
    [
        (2, 2),
        (4, 4),
    ],
)
def test_pad_to_dimensions_returns_independent_image(
    target_size: tuple[int, int],
) -> None:
    source = Image.new(
        "RGB",
        (2, 2),
        (255, 0, 0),
    )

    try:
        original_content = source.tobytes()

        result = ImageProcessor.pad_to_dimensions(
            source,
            ImageDimensions(
                width=target_size[0],
                height=target_size[1],
            ),
        )

        try:
            assert result is not source

            offset = (
                0 if target_size == (2, 2) else 1
            )

            result.putpixel(
                (offset, offset),
                (0, 255, 0),
            )

            assert source.getpixel(
                (0, 0)
            ) == (255, 0, 0)

            assert source.tobytes() == original_content

            source.putpixel(
                (0, 0),
                (0, 0, 255),
            )

            assert result.getpixel(
                (offset, offset)
            ) == (0, 255, 0)

        finally:
            result.close()

        assert source.getpixel(
            (0, 0)
        ) == (0, 0, 255)

    finally:
        source.close()

@pytest.mark.parametrize(
    "target_size",
    [
        (2, 2),
        (4, 4),
    ],
)
def test_pad_to_dimensions_closes_intermediates_on_compositing_failure(
    monkeypatch: pytest.MonkeyPatch,
    target_size: tuple[int, int],
) -> None:
    source = Image.new(
        "RGBA",
        (2, 2),
        (255, 0, 0, 128),
    )

    created_images: list[Image.Image] = []
    closed_images: list[Image.Image] = []

    original_new = Image.new
    original_convert = Image.Image.convert
    original_getchannel = Image.Image.getchannel
    original_close = Image.Image.close

    def tracking_new(*args, **kwargs):
        result = original_new(*args, **kwargs)
        created_images.append(result)
        return result

    def tracking_convert(image, *args, **kwargs):
        result = original_convert(
            image,
            *args,
            **kwargs,
        )
        created_images.append(result)
        return result

    def tracking_getchannel(image, *args, **kwargs):
        result = original_getchannel(
            image,
            *args,
            **kwargs,
        )
        created_images.append(result)
        return result

    def tracking_close(image):
        closed_images.append(image)
        return original_close(image)

    def failing_paste(_image, *_args, **_kwargs):
        raise OSError(
            "Simulated compositing failure."
        )

    try:
        original_content = source.tobytes()

        with monkeypatch.context() as patch:
            patch.setattr(
                Image,
                "new",
                tracking_new,
            )
            patch.setattr(
                Image.Image,
                "convert",
                tracking_convert,
            )
            patch.setattr(
                Image.Image,
                "getchannel",
                tracking_getchannel,
            )
            patch.setattr(
                Image.Image,
                "close",
                tracking_close,
            )
            patch.setattr(
                Image.Image,
                "paste",
                failing_paste,
            )

            with pytest.raises(
                OSError,
                match="Simulated compositing failure",
            ):
                ImageProcessor.pad_to_dimensions(
                    source,
                    ImageDimensions(
                        width=target_size[0],
                        height=target_size[1],
                    ),
                )

        assert created_images

        assert all(
            any(
                closed is created
                for closed in closed_images
            )
            for created in created_images
        )

        assert not any(
            closed is source
            for closed in closed_images
        )

        assert source.tobytes() == original_content

    finally:
        for created in created_images:
            if created is not source:
                created.close()

        source.close()

@pytest.mark.parametrize(
    "failure_stage",
    [
        "resize",
        "padding",
    ],
)
def test_process_closes_intermediates_on_processing_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure_stage: str,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "processed.png"

    create_test_image(
        source_path,
        (200, 100),
    )

    original_content = source_path.read_bytes()

    created_images: list[Image.Image] = []
    closed_images: list[Image.Image] = []

    original_convert = Image.Image.convert
    original_resize = Image.Image.resize
    original_close = Image.Image.close

    def tracking_convert(image, *args, **kwargs):
        result = original_convert(
            image,
            *args,
            **kwargs,
        )
        created_images.append(result)
        return result

    def tracking_resize(image, *args, **kwargs):
        if failure_stage == "resize":
            raise OSError(
                "Simulated resize failure."
            )

        result = original_resize(
            image,
            *args,
            **kwargs,
        )
        created_images.append(result)
        return result

    def tracking_close(image):
        closed_images.append(image)
        return original_close(image)

    def failing_padding(_image, _target):
        raise OSError(
            "Simulated padding failure."
        )

    try:
        with monkeypatch.context() as patch:
            patch.setattr(
                Image.Image,
                "convert",
                tracking_convert,
            )
            patch.setattr(
                Image.Image,
                "resize",
                tracking_resize,
            )
            patch.setattr(
                Image.Image,
                "close",
                tracking_close,
            )

            if failure_stage == "padding":
                patch.setattr(
                    ImageProcessor,
                    "pad_to_dimensions",
                    staticmethod(failing_padding),
                )

            with pytest.raises(
                OSError,
                match=f"Simulated {failure_stage} failure",
            ):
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
                    minimum_aspect_ratio=1.0,
                    maximum_aspect_ratio=1.0,
                )

        assert created_images

        assert all(
            any(
                closed is created
                for closed in closed_images
            )
            for created in created_images
        )

        assert not output_path.exists()
        assert source_path.read_bytes() == original_content

    finally:
        for created in created_images:
            created.close()

@pytest.mark.parametrize(
    "collision_type",
    [
        "identical",
        "equivalent",
        "symlink",
        "hardlink",
    ],
)
def test_process_rejects_source_output_collision(
    tmp_path: Path,
    collision_type: str,
) -> None:
    source_path = tmp_path / "source.png"

    create_test_image(
        source_path,
        (200, 100),
    )

    original_content = source_path.read_bytes()

    if collision_type == "identical":
        output_path = source_path

    elif collision_type == "equivalent":
        nested_path = tmp_path / "nested"
        nested_path.mkdir()

        output_path = (
            nested_path / ".." / source_path.name
        )

    elif collision_type == "symlink":
        output_path = tmp_path / "alias.png"
        output_path.symlink_to(source_path)

    else:
        output_path = tmp_path / "alias.png"
        output_path.hardlink_to(source_path)

    assert output_path.samefile(source_path)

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
        )

    assert source_path.is_file()
    assert source_path.read_bytes() == original_content
    assert output_path.samefile(source_path)

    if collision_type == "symlink":
        assert output_path.is_symlink()

    with Image.open(source_path) as source:
        assert source.size == (200, 100)
        assert source.format == "PNG"

def test_process_accepts_distinct_source_and_output_paths(
    tmp_path: Path,
) -> None:
    source_directory = tmp_path / "source"
    output_directory = tmp_path / "output"

    source_directory.mkdir()
    output_directory.mkdir()

    source_path = source_directory / "image.png"
    output_path = output_directory / "image.png"

    create_test_image(
        source_path,
        (200, 100),
    )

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
    )

    assert result == output_path
    assert output_path.is_file()
    assert not output_path.samefile(source_path)
    assert source_path.read_bytes() == original_content

    with Image.open(source_path) as source:
        assert source.size == (200, 100)

    with Image.open(output_path) as processed:
        assert processed.size == (100, 50)
        assert processed.mode == "RGB"
        assert processed.format == "PNG"

@pytest.mark.parametrize(
    "unexpected_size",
    [
        (80, 80),
        (120, 120),
        (100, 50),
        (50, 100),
    ],
)
def test_process_rejects_unexpected_final_dimensions(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    unexpected_size: tuple[int, int],
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "processed.png"

    create_test_image(
        source_path,
        (200, 100),
    )

    original_content = source_path.read_bytes()

    created_images: list[Image.Image] = []
    closed_images: list[Image.Image] = []

    original_close = Image.Image.close

    def unexpected_padding(
        _image: Image.Image,
        _target: ImageDimensions,
    ) -> Image.Image:
        result = Image.new(
            "RGB",
            unexpected_size,
            "white",
        )

        created_images.append(result)

        return result

    def tracking_close(image: Image.Image):
        closed_images.append(image)
        return original_close(image)

    try:
        with monkeypatch.context() as patch:
            patch.setattr(
                ImageProcessor,
                "pad_to_dimensions",
                staticmethod(unexpected_padding),
            )

            patch.setattr(
                Image.Image,
                "close",
                tracking_close,
            )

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
                    minimum_aspect_ratio=1.0,
                    maximum_aspect_ratio=1.0,
                )

        assert len(created_images) == 1

        assert all(
            any(
                closed is created
                for closed in closed_images
            )
            for created in created_images
        )

        assert not output_path.exists()
        assert source_path.read_bytes() == original_content

    finally:
        for created in created_images:
            created.close()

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

@pytest.mark.parametrize(
    "output_exists",
    [False, True],
)
def test_process_preserves_output_state_on_save_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    output_exists: bool,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "prepared.jpg"

    with Image.new("RGB", (800, 600)) as source:
        source.save(source_path)

    source_content = source_path.read_bytes()
    existing_content = b"Existing output must be preserved"

    if output_exists:
        output_path.write_bytes(existing_content)

    original_entries = set(tmp_path.iterdir())

    save_error = OSError("Image encoding failed.")

    def failing_save(
        self: Image.Image,
        fp,
        **params,
    ) -> None:
        assert self.mode == "RGB"
        assert params.pop("format") == "JPEG"
        assert not params

        if hasattr(fp, "write"):
            fp.write(b"Partial encoded image")
        else:
            Path(fp).write_bytes(b"Partial encoded image")

        raise save_error

    monkeypatch.setattr(
        Image.Image,
        "save",
        failing_save,
    )

    with pytest.raises(OSError) as error:
        ImageProcessor.process(
            attachment=ImageAttachment(path=source_path),
            maximum=ImageDimensions(
                width=400,
                height=400,
            ),
            output_path=output_path,
            output_format="JPEG",
        )

    assert error.value is save_error
    assert source_path.read_bytes() == source_content

    if output_exists:
        assert output_path.read_bytes() == existing_content
    else:
        assert not output_path.exists()

    assert set(tmp_path.iterdir()) == original_entries

@pytest.mark.parametrize(
    "output_exists",
    [False, True],
)
def test_process_preserves_output_state_on_staged_flush_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    output_exists: bool,
) -> None:
    from importlib import import_module

    processor_module = import_module(
        "socialflow.modules.posts.services.image_processor"
    )

    source_path = tmp_path / "source.png"
    output_path = tmp_path / "prepared.jpg"

    with Image.new("RGB", (800, 600)) as source:
        source.save(source_path)

    source_content = source_path.read_bytes()
    existing_content = b"Existing output must be preserved"

    if output_exists:
        output_path.write_bytes(existing_content)

    original_entries = set(tmp_path.iterdir())

    flush_error = OSError("Staged output flush failed.")

    original_temporary_file = processor_module.NamedTemporaryFile

    def failing_temporary_file(*args, **kwargs):
        temporary_file = original_temporary_file(
            *args,
            **kwargs,
        )

        def failing_flush() -> NoReturn:
            raise flush_error

        temporary_file.flush = failing_flush

        return temporary_file

    monkeypatch.setattr(
        processor_module,
        "NamedTemporaryFile",
        failing_temporary_file,
    )

    with pytest.raises(OSError) as error:
        ImageProcessor.process(
            attachment=ImageAttachment(path=source_path),
            maximum=ImageDimensions(
                width=400,
                height=400,
            ),
            output_path=output_path,
            output_format="JPEG",
        )

    assert error.value is flush_error
    assert source_path.read_bytes() == source_content

    if output_exists:
        assert output_path.read_bytes() == existing_content
    else:
        assert not output_path.exists()

    assert set(tmp_path.iterdir()) == original_entries

@pytest.mark.parametrize(
    "output_exists",
    [False, True],
)
def test_process_preserves_output_on_atomic_replace_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    output_exists: bool,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "prepared.jpg"

    with Image.new("RGB", (800, 600)) as source:
        source.save(source_path)

    source_content = source_path.read_bytes()
    existing_content = b"Existing output must be preserved"

    if output_exists:
        output_path.write_bytes(existing_content)

    original_entries = set(tmp_path.iterdir())

    replace_error = OSError("Atomic output replacement failed.")

    def failing_replace(
        path: Path,
        target: Path,
    ) -> NoReturn:
        assert path != output_path
        assert target == output_path
        assert path.is_file()
        assert path.stat().st_size > 0

        raise replace_error

    monkeypatch.setattr(
        Path,
        "replace",
        failing_replace,
    )

    with pytest.raises(OSError) as error:
        ImageProcessor.process(
            attachment=ImageAttachment(path=source_path),
            maximum=ImageDimensions(
                width=400,
                height=400,
            ),
            output_path=output_path,
            output_format="JPEG",
        )

    assert error.value is replace_error
    assert source_path.read_bytes() == source_content

    if output_exists:
        assert output_path.read_bytes() == existing_content
    else:
        assert not output_path.exists()

    assert set(tmp_path.iterdir()) == original_entries

def test_process_atomically_replaces_existing_output(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "source.png"
    output_path = tmp_path / "prepared.jpg"
    original_link = tmp_path / "original.jpg"

    with Image.new("RGB", (800, 600)) as source:
        source.save(source_path)

    source_content = source_path.read_bytes()
    existing_content = b"Original destination content"

    output_path.write_bytes(existing_content)
    original_link.hardlink_to(output_path)

    original_entries = set(tmp_path.iterdir())

    result = ImageProcessor.process(
        attachment=ImageAttachment(path=source_path),
        maximum=ImageDimensions(
            width=400,
            height=400,
        ),
        output_path=output_path,
        output_format="JPEG",
    )

    assert result == output_path
    assert source_path.read_bytes() == source_content
    assert original_link.read_bytes() == existing_content
    assert not output_path.samefile(original_link)

    with Image.open(output_path) as processed:
        assert processed.format == "JPEG"
        assert processed.size == (400, 300)
        processed.verify()

    assert set(tmp_path.iterdir()) == original_entries

def test_atomic_output_cleanup_logs_safe_diagnostic_information(
    tmp_path,
    monkeypatch,
    caplog,
):
    output_path = tmp_path / "output.jpg"
    output_path.write_bytes(b"existing output")

    replace_error = OSError(
        "Sensitive output replacement failure."
    )
    cleanup_error = PermissionError(
        "Sensitive staged output cleanup failure."
    )

    original_unlink = Path.unlink
    cleanup_attempts = []

    def failing_replace(_self, _target):
        raise replace_error

    def failing_unlink(self, *args, **kwargs):
        if self.parent == tmp_path and self.suffix == ".tmp":
            cleanup_attempts.append(self)
            raise cleanup_error

        return original_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "replace", failing_replace)
    monkeypatch.setattr(Path, "unlink", failing_unlink)

    try:
        with Image.new("RGB", (100, 100)) as image:
            with pytest.raises(OSError) as error:
                ImageProcessor._save_image_atomically(
                    image,
                    output_path,
                    "JPEG",
                )

        assert error.value is replace_error
        assert output_path.read_bytes() == b"existing output"

        assert len(cleanup_attempts) == 1
        assert cleanup_attempts[0].is_file()

        assert "Failed to remove staged image output" in caplog.text
        assert "PermissionError" in caplog.text

        assert str(replace_error) not in caplog.text
        assert str(cleanup_error) not in caplog.text
        assert str(tmp_path) not in caplog.text
        assert "Traceback" not in caplog.text

        assert all(
            record.exc_info is None
            for record in caplog.records
        )

    finally:
        for path in cleanup_attempts:
            original_unlink(path, missing_ok=True)