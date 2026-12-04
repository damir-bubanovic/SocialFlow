from stat import S_ISREG
import logging
from pathlib import Path
from uuid import uuid4
from tempfile import mkdtemp

from socialflow.modules.posts.services.destination_image_processor import (
    DestinationImageProcessor,
)
from socialflow.modules.posts.services.image_profile_provider import (
    ImageProfileProvider,
)
from socialflow.modules.posts.services.prepared_image import PreparedImage
from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.core.destination import PublishingDestination


logger = logging.getLogger(__name__)


class ImagePreparationService:
    """Prepares image attachments for publishing destinations."""

    def __init__(
        self,
        profile_provider: ImageProfileProvider,
    ) -> None:
        self._profile_provider = profile_provider

    def prepare(
            self,
            attachment: ImageAttachment,
            destination: PublishingDestination,
            output_path: Path,
    ) -> Path:
        """Prepare an image according to its destination profile."""
        profile = self._profile_provider.profile_for(destination)

        return DestinationImageProcessor.process(
            attachment=attachment,
            profile=profile,
            output_path=output_path,
        )

    def prepare_all(
            self,
            attachments: tuple[ImageAttachment, ...],
            destination: PublishingDestination,
            output_directory: Path,
    ) -> tuple[PreparedImage, ...]:
        """Prepare privately and publish completed images exclusively."""
        output_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        prepared_images: list[PreparedImage] = []
        output_paths: dict[Path, tuple[int, int]] = {}
        staging_paths: list[Path] = []
        staging_directories: list[Path] = []

        try:
            for index, attachment in enumerate(
                    attachments,
                    start=1,
            ):
                filename = self._output_filename(
                    attachment=attachment,
                    destination=destination,
                    index=index,
                )

                staging_directory = Path(
                    mkdtemp(
                        prefix=".socialflow-",
                        dir=output_directory,
                    )
                )

                staging_directories.append(staging_directory)

                staged_path = staging_directory / filename
                staging_paths.append(staged_path)

                prepared_path = self.prepare(
                    attachment=attachment,
                    destination=destination,
                    output_path=staged_path,
                )

                if prepared_path != staged_path:
                    raise ValueError(
                        "Prepared image path does not match "
                        "the expected staging path."
                    )

                try:
                    output_stat = staged_path.lstat()
                except FileNotFoundError as error:
                    raise ValueError(
                        "Prepared image output is missing."
                    ) from error

                if (
                        not S_ISREG(output_stat.st_mode)
                        or output_stat.st_nlink != 1
                ):
                    raise ValueError(
                        "Prepared image output must be "
                        "an independent regular file."
                    )

                if output_stat.st_size == 0:
                    raise ValueError(
                        "Prepared image output is empty."
                    )

                output_identity = (
                    output_stat.st_dev,
                    output_stat.st_ino,
                )

                output_path = self._publish_prepared_output(
                    staged_path=staged_path,
                    output_path=output_directory / filename,
                )

                output_paths[output_path] = output_identity

                staged_path.unlink()
                staging_paths.remove(staged_path)

                staging_directory.rmdir()
                staging_directories.remove(staging_directory)

                prepared_images.append(
                    PreparedImage(
                        source=attachment,
                        destination=destination,
                        path=output_path,
                    )
                )

        except BaseException:
            for output_path, output_identity in output_paths.items():
                try:
                    try:
                        output_stat = output_path.lstat()
                    except FileNotFoundError:
                        continue

                    current_identity = (
                        output_stat.st_dev,
                        output_stat.st_ino,
                    )

                    if (
                            not S_ISREG(output_stat.st_mode)
                            or current_identity != output_identity
                    ):
                        continue

                    output_path.unlink(missing_ok=True)

                except OSError:
                    logger.exception(
                        "Failed to remove partially prepared image: %s",
                        output_path,
                    )

            for staged_path in staging_paths:
                try:
                    try:
                        staged_stat = staged_path.lstat()
                    except FileNotFoundError:
                        continue

                    if (
                            not S_ISREG(staged_stat.st_mode)
                            or staged_stat.st_nlink != 1
                    ):
                        continue

                    staged_path.unlink(missing_ok=True)

                except OSError:
                    logger.exception(
                        "Failed to remove partially prepared image: %s",
                        staged_path,
                    )

            for staging_directory in staging_directories:
                try:
                    staging_directory.rmdir()
                except OSError:
                    logger.exception(
                        "Failed to remove image staging directory: %s",
                        staging_directory,
                    )

            raise

        return tuple(prepared_images)

    @staticmethod
    def _publish_prepared_output(
            staged_path: Path,
            output_path: Path,
    ) -> Path:
        """Publish a completed image without overwriting existing files."""
        base_output_path = output_path

        while True:
            try:
                output_path.hardlink_to(staged_path)
                return output_path

            except FileExistsError:
                output_path = base_output_path.with_name(
                    f"{base_output_path.stem}-{uuid4().hex}"
                    f"{base_output_path.suffix}"
                )

    def _output_filename(
        self,
        attachment: ImageAttachment,
        destination: PublishingDestination,
        index: int,
    ) -> str:
        """Build a predictable filename for a prepared image."""
        profile = self._profile_provider.profile_for(destination)

        extensions = {
            "JPEG": ".jpg",
            "PNG": ".png",
            "WEBP": ".webp",
        }

        extension = extensions[profile.output_format]

        return (
            f"{attachment.path.stem}-"
            f"{destination.value}-"
            f"{index}"
            f"{extension}"
        )

    @staticmethod
    def _validate_cleanup_path(
            source_path: Path,
            prepared_path: Path,
    ) -> None:
        """Reject cleanup paths referencing the original source."""
        if source_path.resolve() == prepared_path.resolve():
            raise ValueError(
                "Prepared image cleanup must not remove "
                "the source image."
            )

        try:
            same_file = source_path.samefile(prepared_path)
        except FileNotFoundError:
            return

        if same_file:
            raise ValueError(
                "Prepared image cleanup must not remove "
                "the source image."
            )

    @staticmethod
    def cleanup(
            prepared_images: tuple[PreparedImage, ...],
    ) -> None:
        """Remove prepared files while protecting all batch sources."""
        source_paths = {
            prepared_image.source.path
            for prepared_image in prepared_images
        }

        for prepared_image in prepared_images:
            for source_path in source_paths:
                ImagePreparationService._validate_cleanup_path(
                    source_path=source_path,
                    prepared_path=prepared_image.path,
                )

        first_error: OSError | None = None

        for prepared_image in prepared_images:
            try:
                prepared_image.remove_output()
            except OSError as error:
                if first_error is None:
                    first_error = error

                logger.exception(
                    "Failed to remove prepared image: %s",
                    prepared_image.path,
                )

        if first_error is not None:
            raise first_error
