"""Image processor transparency tests."""

from pathlib import Path
import pytest
from PIL import Image
from socialflow.modules.posts.services.image_processor import (
    ImageDimensions,
    ImageProcessor,
)
from socialflow.modules.posts.models.image_attachment import ImageAttachment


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
