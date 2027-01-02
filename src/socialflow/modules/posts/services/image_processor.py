from pathlib import Path
from contextlib import ExitStack, closing
from dataclasses import dataclass
from math import ceil, isfinite
from tempfile import NamedTemporaryFile
import logging

from PIL import Image

from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.infrastructure.diagnostic_formatter import (
    DiagnosticFormatter,
)


logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ImageDimensions:
    """Width and height of an image in pixels."""

    width: int
    height: int

    def __post_init__(self) -> None:
        """Validate positive integer image dimensions."""
        if type(self.width) is not int:
            raise TypeError("Image width must be an integer.")

        if type(self.height) is not int:
            raise TypeError("Image height must be an integer.")

        if self.width <= 0:
            raise ValueError("Image width must be greater than zero.")

        if self.height <= 0:
            raise ValueError("Image height must be greater than zero.")


class ImageProcessor:
    """Provides platform-independent image processing operations."""

    @staticmethod
    def dimensions(
        attachment: ImageAttachment,
    ) -> ImageDimensions:
        """Return the original dimensions of an image."""
        with Image.open(attachment.path) as image:
            width, height = image.size

        return ImageDimensions(
            width=width,
            height=height,
        )

    @staticmethod
    def aspect_ratio(dimensions: ImageDimensions) -> float:
        """Return the width-to-height aspect ratio."""
        return dimensions.width / dimensions.height

    @staticmethod
    def _validate_aspect_ratio_limits(
        minimum: float | None,
        maximum: float | None,
    ) -> None:
        """Validate optional aspect-ratio constraints."""
        for limit in (minimum, maximum):
            if limit is not None and (
                not isfinite(limit) or limit <= 0
            ):
                raise ValueError(
                    "Aspect-ratio limits must be finite "
                    "positive numbers."
                )

        if (
            minimum is not None
            and maximum is not None
            and minimum > maximum
        ):
            raise ValueError(
                "Minimum aspect ratio cannot exceed "
                "maximum aspect ratio."
            )

    @staticmethod
    def aspect_ratio_is_allowed(
            dimensions: ImageDimensions,
            minimum: float | None,
            maximum: float | None,
    ) -> bool:
        """Return whether dimensions satisfy optional aspect-ratio limits."""
        ImageProcessor._validate_aspect_ratio_limits(
            minimum=minimum,
            maximum=maximum,
        )
        ratio = ImageProcessor.aspect_ratio(dimensions)

        if minimum is not None and ratio < minimum:
            return False

        if maximum is not None and ratio > maximum:
            return False

        return True

    @staticmethod
    def calculate_aspect_ratio_dimensions(
            source: ImageDimensions,
            minimum: float | None,
            maximum: float | None,
    ) -> ImageDimensions:
        """Return dimensions constrained to optional aspect-ratio limits."""
        ImageProcessor._validate_aspect_ratio_limits(
            minimum=minimum,
            maximum=maximum,
        )
        ratio = ImageProcessor.aspect_ratio(source)

        try:
            if minimum is not None and ratio < minimum:
                return ImageDimensions(
                    width=ceil(source.height * minimum),
                    height=source.height,
                )

            if maximum is not None and ratio > maximum:
                return ImageDimensions(
                    width=source.width,
                    height=ceil(source.width / maximum),
                )

        except OverflowError as error:
            raise ValueError(
                "Aspect-ratio dimension calculation "
                "exceeds the supported numeric range."
            ) from error

        return source

    @staticmethod
    def _convert_to_rgb(
            image: Image.Image,
    ) -> Image.Image:
        """Return an independent RGB image composited against white."""
        if (
                "A" in image.getbands()
                or "a" in image.getbands()
                or "transparency" in image.info
        ):
            with closing(image.convert("RGBA")) as rgba:
                converted = Image.new(
                    "RGB",
                    rgba.size,
                    "white",
                )

                try:
                    with closing(rgba.getchannel("A")) as alpha:
                        converted.paste(
                            rgba,
                            (0, 0),
                            alpha,
                        )

                    return converted

                except BaseException:
                    converted.close()
                    raise

        return image.convert("RGB")

    @staticmethod
    def pad_to_dimensions(
            image: Image.Image,
            target: ImageDimensions,
    ) -> Image.Image:
        """Return an independent RGB image padded against white."""
        if image.width > target.width or image.height > target.height:
            raise ValueError(
                "Target dimensions cannot be smaller than the source image."
            )

        if image.width == target.width and image.height == target.height:
            return ImageProcessor._convert_to_rgb(image)

        padded = Image.new(
            "RGB",
            (target.width, target.height),
            "white",
        )

        try:
            x = (target.width - image.width) // 2
            y = (target.height - image.height) // 2

            if (
                    image.mode == "RGB"
                    and "transparency" not in image.info
            ):
                padded.paste(
                    image,
                    (x, y),
                )
            else:
                with closing(
                        ImageProcessor._convert_to_rgb(image)
                ) as converted:
                    padded.paste(
                        converted,
                        (x, y),
                    )

            return padded

        except BaseException:
            padded.close()
            raise

    @staticmethod
    def calculate_fit_dimensions(
        source: ImageDimensions,
        maximum: ImageDimensions,
    ) -> ImageDimensions:
        """Fit dimensions inside a maximum size without distortion."""
        if source.width <= maximum.width and source.height <= maximum.height:
            return source

        scale = min(
            maximum.width / source.width,
            maximum.height / source.height,
        )

        return ImageDimensions(
            width=max(
                1,
                min(maximum.width, round(source.width * scale)),
            ),
            height=max(
                1,
                min(maximum.height, round(source.height * scale)),
            ),
        )

    @staticmethod
    def _validate_output_path(
            source_path: Path,
            output_path: Path,
    ) -> None:
        """Prevent processed output from overwriting the source."""
        if source_path.resolve() == output_path.resolve():
            raise ValueError(
                "Output path must not reference the source image."
            )

        try:
            same_file = source_path.samefile(output_path)
        except FileNotFoundError:
            return

        if same_file:
            raise ValueError(
                "Output path must not reference the source image."
            )

    @staticmethod
    def _validate_aspect_ratio_feasibility(
            maximum: ImageDimensions,
            minimum_ratio: float | None,
            maximum_ratio: float | None,
    ) -> None:
        """Reject aspect-ratio limits outside achievable bounds."""
        smallest_ratio = 1 / maximum.height
        largest_ratio = maximum.width

        if (
                minimum_ratio is not None
                and minimum_ratio > largest_ratio
        ) or (
                maximum_ratio is not None
                and maximum_ratio < smallest_ratio
        ):
            raise ValueError(
                "Cannot satisfy aspect-ratio limits "
                "within maximum image dimensions."
            )

    @staticmethod
    def _find_feasible_aspect_dimensions(
        maximum: ImageDimensions,
        minimum_ratio: float | None,
        maximum_ratio: float | None,
    ) -> ImageDimensions:
        """Find the largest feasible canvas within dimension limits."""
        for height in range(maximum.height, 0, -1):
            width = maximum.width

            if maximum_ratio is not None:
                low = 1
                high = maximum.width
                width = 0

                while low <= high:
                    candidate = (low + high) // 2

                    if candidate / height <= maximum_ratio:
                        width = candidate
                        low = candidate + 1
                    else:
                        high = candidate - 1

            if width < 1:
                continue

            dimensions = ImageDimensions(
                width=width,
                height=height,
            )

            if ImageProcessor.aspect_ratio_is_allowed(
                dimensions,
                minimum=minimum_ratio,
                maximum=maximum_ratio,
            ):
                return dimensions

        raise ValueError(
            "Cannot satisfy aspect-ratio limits "
            "within maximum image dimensions."
        )

    @staticmethod
    def _save_image_atomically(
            image: Image.Image,
            output_path: Path,
            output_format: str,
    ) -> None:
        """Publish a fully encoded image through atomic replacement."""
        staged_path: Path | None = None

        try:
            with NamedTemporaryFile(
                    mode="w+b",
                    dir=output_path.parent,
                    prefix=f".{output_path.name}-",
                    suffix=".tmp",
                    delete=False,
            ) as staged_output:
                staged_path = Path(staged_output.name)

                image.save(
                    staged_output,
                    format=output_format,
                )

                staged_output.flush()

            staged_path.replace(output_path)
            staged_path = None

        finally:
            if staged_path is not None:
                try:
                    staged_path.unlink(missing_ok=True)
                except OSError as error:
                    logger.error(
                        "Failed to remove staged image output: %s",
                        DiagnosticFormatter.format(error),
                    )

    @staticmethod
    def process(
            attachment: ImageAttachment,
            maximum: ImageDimensions,
            output_path: Path,
            output_format: str,
            minimum_aspect_ratio: float | None = None,
            maximum_aspect_ratio: float | None = None,
    ) -> Path:
        """Process an image and save the result without changing the source."""
        ImageProcessor._validate_aspect_ratio_limits(
            minimum=minimum_aspect_ratio,
            maximum=maximum_aspect_ratio,
        )

        ImageProcessor._validate_aspect_ratio_feasibility(
            maximum=maximum,
            minimum_ratio=minimum_aspect_ratio,
            maximum_ratio=maximum_aspect_ratio,
        )

        ImageProcessor._validate_output_path(
            source_path=attachment.path,
            output_path=output_path,
        )

        with Image.open(attachment.path) as source, ExitStack() as resources:
            image = ImageProcessor._convert_to_rgb(source)
            resources.callback(image.close)

            source_dimensions = ImageDimensions(
                width=image.width,
                height=image.height,
            )

            aspect_dimensions = (
                ImageProcessor.calculate_aspect_ratio_dimensions(
                    source_dimensions,
                    minimum=minimum_aspect_ratio,
                    maximum=maximum_aspect_ratio,
                )
            )

            canvas_dimensions = (
                ImageProcessor.calculate_fit_dimensions(
                    aspect_dimensions,
                    maximum,
                )
            )

            if not ImageProcessor.aspect_ratio_is_allowed(
                    canvas_dimensions,
                    minimum=minimum_aspect_ratio,
                    maximum=maximum_aspect_ratio,
            ):
                corrected_canvas = (
                    ImageProcessor.calculate_aspect_ratio_dimensions(
                        canvas_dimensions,
                        minimum=minimum_aspect_ratio,
                        maximum=maximum_aspect_ratio,
                    )
                )

                if (
                        corrected_canvas.width > maximum.width
                        or corrected_canvas.height > maximum.height
                        or not ImageProcessor.aspect_ratio_is_allowed(
                    corrected_canvas,
                    minimum=minimum_aspect_ratio,
                    maximum=maximum_aspect_ratio,
                )
                ):
                    corrected_canvas = (
                        ImageProcessor._find_feasible_aspect_dimensions(
                            maximum=maximum,
                            minimum_ratio=minimum_aspect_ratio,
                            maximum_ratio=maximum_aspect_ratio,
                        )
                    )

                canvas_dimensions = corrected_canvas

            fitted_dimensions = (
                ImageProcessor.calculate_fit_dimensions(
                    source_dimensions,
                    canvas_dimensions,
                )
            )

            if (
                    image.width != fitted_dimensions.width
                    or image.height != fitted_dimensions.height
            ):
                image = image.resize(
                    (
                        fitted_dimensions.width,
                        fitted_dimensions.height,
                    ),
                    Image.Resampling.LANCZOS,
                )
                resources.callback(image.close)

            if (
                    image.width != canvas_dimensions.width
                    or image.height != canvas_dimensions.height
            ):
                image = ImageProcessor.pad_to_dimensions(
                    image,
                    canvas_dimensions,
                )
                resources.callback(image.close)

            final_dimensions = ImageDimensions(
                width=image.width,
                height=image.height,
            )

            if final_dimensions != canvas_dimensions:
                raise ValueError(
                    "Processed image dimensions do not match "
                    "the calculated destination canvas."
                )

            if (
                    final_dimensions.width > maximum.width
                    or final_dimensions.height > maximum.height
            ):
                raise ValueError(
                    "Processed image dimensions exceed "
                    "the maximum destination dimensions."
                )

            if not ImageProcessor.aspect_ratio_is_allowed(
                    final_dimensions,
                    minimum=minimum_aspect_ratio,
                    maximum=maximum_aspect_ratio,
            ):
                raise ValueError(
                    "Processed image does not satisfy "
                    "destination aspect-ratio limits."
                )

            ImageProcessor._save_image_atomically(
                image=image,
                output_path=output_path,
                output_format=output_format,
            )

            return output_path