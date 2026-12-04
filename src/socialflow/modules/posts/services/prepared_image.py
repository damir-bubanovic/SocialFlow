from pathlib import Path
from threading import Lock
from dataclasses import dataclass, field

from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.models.image_attachment import ImageAttachment


@dataclass(frozen=True, slots=True)
class PreparedImage:
    """An image prepared for a specific publishing destination."""

    source: ImageAttachment
    destination: PublishingDestination
    path: Path

    _output_identity: tuple[int, int, int] | None = field(
        default=None,
        init=False,
        repr=False,
        compare=False,
    )

    _cleanup_completed: bool = field(
        default=False,
        init=False,
        repr=False,
        compare=False,
    )
    _cleanup_lock: Lock = field(
        default_factory=Lock,
        init=False,
        repr=False,
        compare=False,
    )

    def __post_init__(self) -> None:
        """Validate prepared image field types."""
        if not isinstance(self.source, ImageAttachment):
            raise TypeError(
                "Prepared image source must be an ImageAttachment."
            )

        if not isinstance(self.destination, PublishingDestination):
            raise TypeError(
                "Prepared image destination must be a PublishingDestination."
            )

        if not isinstance(self.path, Path):
            raise TypeError(
                "Prepared image path must be a Path."
            )

        object.__setattr__(
            self,
            "_output_identity",
            self._read_output_identity(),
        )

    def _read_output_identity(
            self,
    ) -> tuple[int, int, int] | None:
        """Read output identity without following symbolic links."""
        try:
            file_stat = self.path.lstat()
        except FileNotFoundError:
            return None

        return (
            file_stat.st_dev,
            file_stat.st_ino,
            file_stat.st_ctime_ns,
        )

    @staticmethod
    def validate_cleanup_path(
            source_path: Path,
            prepared_path: Path,
    ) -> None:
        """Reject cleanup paths referencing a source image."""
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

    def remove_output(self) -> None:
        """Remove the original prepared output at most once."""
        with self._cleanup_lock:
            if self._cleanup_completed:
                return

            self.validate_cleanup_path(
                source_path=self.source.path,
                prepared_path=self.path,
            )

            current_identity = self._read_output_identity()

            if (
                    self._output_identity is not None
                    and current_identity == self._output_identity
            ):
                self.path.unlink(missing_ok=True)

            object.__setattr__(
                self,
                "_cleanup_completed",
                True,
            )