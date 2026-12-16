"""Image processor ownership tests."""

from pathlib import Path
import pytest
from PIL import Image
from socialflow.modules.posts.services.image_processor import (
    ImageDimensions,
    ImageProcessor,
)
from socialflow.modules.posts.models.image_attachment import ImageAttachment

from tests.modules.posts.services.image_test_helpers import create_test_image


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
