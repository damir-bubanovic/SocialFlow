"""Image processor basic tests."""

from pathlib import Path
from typing import cast
import pytest
from PIL import Image
from socialflow.modules.posts.services.image_processor import (
    ImageDimensions,
    ImageProcessor,
)
from socialflow.modules.posts.models.image_attachment import ImageAttachment

from tests.modules.posts.services.image_test_helpers import create_test_image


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
