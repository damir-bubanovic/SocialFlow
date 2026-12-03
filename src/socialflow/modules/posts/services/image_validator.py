import warnings

from PIL import Image, UnidentifiedImageError

from socialflow.modules.posts.models.image_attachment import ImageAttachment


class ImageValidator:
    """Validates that image attachments contain readable image data."""

    @staticmethod
    def validate(attachment: ImageAttachment) -> None:
        """Validate image readability, format, pixel safety and decoding."""
        expected_formats = {
            ".jpg": "JPEG",
            ".jpeg": "JPEG",
            ".png": "PNG",
            ".webp": "WEBP",
        }

        expected_format = expected_formats[
            attachment.path.suffix.lower()
        ]

        try:
            with warnings.catch_warnings():
                warnings.simplefilter(
                    "error",
                    Image.DecompressionBombWarning,
                )

                with Image.open(attachment.path) as image:
                    if image.format != expected_format:
                        raise ValueError(
                            "Image content does not match its extension."
                        )

                    image.verify()

                with Image.open(attachment.path) as image:
                    if image.format != expected_format:
                        raise ValueError(
                            "Image content does not match its extension."
                        )

                    image.load()

        except (
            Image.DecompressionBombWarning,
            Image.DecompressionBombError,
        ):
            raise ValueError(
                "Image exceeds the safe pixel limit."
            ) from None

        except (UnidentifiedImageError, OSError) as error:
            raise ValueError(
                f"Unreadable image file: {attachment.path}"
            ) from error
