import logging
import os
import shutil
import stat
import tempfile
from hashlib import sha256
from itertools import count
from pathlib import Path
from uuid import uuid4

from socialflow.modules.posts.models.image_attachment import ImageAttachment


logger = logging.getLogger(__name__)


PublicationImageIdentity = tuple[int, int, int, int, int, str]


class PublicationImageStorage:
    """Preserve publication images in application-managed storage."""

    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def store(self, image: ImageAttachment) -> ImageAttachment:
        """Store an independent managed image."""
        stored_image, _identity = self.store_owned(image)

        return stored_image

    def store_owned(
            self,
            image: ImageAttachment,
    ) -> tuple[ImageAttachment, PublicationImageIdentity]:
        """Store an image together with its rollback ownership identity."""
        self._directory.mkdir(parents=True, exist_ok=True)

        staging_directory = Path(
            tempfile.mkdtemp(
                prefix=".publication-image-",
                dir=self._directory,
            )
        )

        staged_path = staging_directory / image.filename
        destination = None
        identity = None

        try:
            with staged_path.open("xb"):
                identity = self._file_identity(staged_path)

                shutil.copy2(image.path, staged_path)

                if self._file_identity(staged_path) != identity:
                    raise ValueError("Staged image ownership changed.")

                staged_stat = staged_path.lstat()

                if (
                    not stat.S_ISREG(staged_stat.st_mode)
                    or staged_stat.st_nlink != 1
                    or staged_path.samefile(image.path)
                ):
                    raise ValueError("Invalid staged publication image.")

                if staged_stat.st_size == 0:
                    raise ValueError("Empty staged publication image.")

                destination = self._publish_staged_image(
                    staged_path,
                    image,
                )

            staged_path.unlink()
            staging_directory.rmdir()

            stored_image = ImageAttachment(path=destination)

            ownership = self.capture_identity(stored_image)

            if ownership[:2] != identity:
                raise ValueError(
                    "Managed publication image ownership changed."
                )

            return stored_image, ownership

        except BaseException:
            if destination is not None and identity is not None:
                self._remove_owned_file(destination, identity)

            if identity is not None:
                self._remove_owned_file(staged_path, identity)

            try:
                staging_directory.rmdir()
            except FileNotFoundError:
                pass
            except OSError:
                logger.warning(
                    "Could not remove publication image staging directory: %s",
                    staging_directory,
                    exc_info=True,
                )

            raise

    def _publish_staged_image(
        self,
        staged_path: Path,
        image: ImageAttachment,
    ) -> Path:
        """Publish a completed copy using an exclusive hardlink."""
        prefix = uuid4().hex

        for index in count():
            filename = (
                f"{prefix}_{image.filename}"
                if index == 0
                else f"{prefix}_{index}_{image.filename}"
            )

            destination = self._directory / filename

            try:
                destination.hardlink_to(staged_path)
            except FileExistsError:
                continue

            return destination

    @classmethod
    def capture_identity(
            cls,
            image: ImageAttachment,
    ) -> PublicationImageIdentity:
        """Capture a consistent filesystem identity and fingerprint."""
        file_stat = image.path.lstat()

        if (
                not stat.S_ISREG(file_stat.st_mode)
                or file_stat.st_nlink != 1
        ):
            raise ValueError("Invalid managed publication image.")

        metadata = cls._identity_metadata(file_stat)
        digest = sha256()

        with image.path.open("rb") as image_file:
            descriptor_stat = os.fstat(image_file.fileno())

            if cls._identity_metadata(descriptor_stat) != metadata:
                raise ValueError(
                    "Managed publication image changed during fingerprinting."
                )

            while chunk := image_file.read(1024 * 1024):
                digest.update(chunk)

            final_descriptor_stat = os.fstat(image_file.fileno())
            final_path_stat = image.path.lstat()

            if (
                    cls._identity_metadata(final_descriptor_stat) != metadata
                    or cls._identity_metadata(final_path_stat) != metadata
            ):
                raise ValueError(
                    "Managed publication image changed during fingerprinting."
                )

        return (
            file_stat.st_dev,
            file_stat.st_ino,
            file_stat.st_ctime_ns,
            file_stat.st_mtime_ns,
            file_stat.st_size,
            digest.hexdigest(),
        )

    @staticmethod
    def _identity_metadata(
            file_stat: os.stat_result,
    ) -> tuple[int, int, int, int, int, int, int]:
        """Return metadata relevant to managed image ownership."""
        return (
            file_stat.st_dev,
            file_stat.st_ino,
            file_stat.st_ctime_ns,
            file_stat.st_mtime_ns,
            file_stat.st_size,
            file_stat.st_mode,
            file_stat.st_nlink,
        )


    @classmethod
    def rollback(
        cls,
        image: ImageAttachment,
        identity: PublicationImageIdentity,
    ) -> None:
        """Remove an unchanged managed image after persistence failure."""
        try:
            if cls.capture_identity(image) != identity:
                return

            image.path.unlink()

        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            logger.warning(
                "Could not roll back managed publication image: %s",
                image.path,
                exc_info=True,
            )

    @staticmethod
    def _file_identity(path: Path) -> tuple[int, int]:
        """Return the filesystem identity without following symlinks."""
        file_stat = path.lstat()

        return file_stat.st_dev, file_stat.st_ino

    @classmethod
    def _remove_owned_file(
        cls,
        path: Path,
        identity: tuple[int, int],
    ) -> None:
        """Remove only the file belonging to the current operation."""
        try:
            file_stat = path.lstat()

            if not stat.S_ISREG(file_stat.st_mode):
                return

            if cls._file_identity(path) != identity:
                return

            path.unlink()

        except FileNotFoundError:
            pass
        except OSError:
            logger.warning(
                "Could not remove owned publication image: %s",
                path,
                exc_info=True,
            )