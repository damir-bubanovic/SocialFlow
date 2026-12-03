from dataclasses import dataclass
from math import isfinite

from socialflow.modules.posts.services.image_processor import ImageDimensions


@dataclass(frozen=True, slots=True)
class ImageProfile:
    """Image processing requirements for a publishing destination."""

    maximum_dimensions: ImageDimensions
    output_format: str
    minimum_aspect_ratio: float | None = None
    maximum_aspect_ratio: float | None = None

    def __post_init__(self) -> None:
        """Validate configured image processing requirements."""
        if not isinstance(self.maximum_dimensions, ImageDimensions):
            raise TypeError(
                "Maximum dimensions must be an ImageDimensions instance."
            )

        if not isinstance(self.output_format, str):
            raise TypeError(
                "Output image format must be a string."
            )

        supported_formats = {
            "JPEG",
            "PNG",
            "WEBP",
        }

        if self.output_format not in supported_formats:
            raise ValueError(
                f"Unsupported output image format: {self.output_format}"
            )

        for ratio in (
            self.minimum_aspect_ratio,
            self.maximum_aspect_ratio,
        ):
            if ratio is None:
                continue

            if type(ratio) not in (int, float):
                raise TypeError(
                    "Aspect ratio must be a number."
                )

            try:
                finite = isfinite(ratio)
            except OverflowError:
                finite = False

            if not finite:
                raise ValueError(
                    "Aspect ratio must be finite."
                )

        if (
            self.minimum_aspect_ratio is not None
            and self.minimum_aspect_ratio <= 0
        ):
            raise ValueError(
                "Minimum aspect ratio must be greater than zero."
            )

        if (
            self.maximum_aspect_ratio is not None
            and self.maximum_aspect_ratio <= 0
        ):
            raise ValueError(
                "Maximum aspect ratio must be greater than zero."
            )

        if (
            self.minimum_aspect_ratio is not None
            and self.maximum_aspect_ratio is not None
            and self.minimum_aspect_ratio > self.maximum_aspect_ratio
        ):
            raise ValueError(
                "Minimum aspect ratio cannot exceed maximum aspect ratio."
            )
