import os
import stat
from pathlib import Path


def ensure_private_directory(directory: Path) -> None:
    """Create and secure an application-owned storage directory."""
    directory.mkdir(
        mode=0o700,
        parents=True,
        exist_ok=True,
    )

    if os.name != "posix":
        return

    descriptor = os.open(
        directory,
        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
    )

    try:
        metadata = os.fstat(descriptor)

        if (
            not stat.S_ISDIR(metadata.st_mode)
            or metadata.st_uid != os.geteuid()
        ):
            raise OSError("Unsafe application storage directory.")

        os.fchmod(descriptor, 0o700)
    finally:
        os.close(descriptor)


def _open_private_file(
    path: str | Path,
    flags: int,
) -> int:
    """Open and validate an application-owned regular file."""
    file_path = Path(path)

    directory_descriptor = os.open(
        file_path.parent,
        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
    )

    try:
        metadata = os.fstat(directory_descriptor)

        if (
            not stat.S_ISDIR(metadata.st_mode)
            or metadata.st_uid != os.geteuid()
        ):
            raise OSError("Unsafe application storage directory.")

        descriptor = os.open(
            file_path.name,
            flags | os.O_NOFOLLOW | os.O_NONBLOCK,
            dir_fd=directory_descriptor,
        )
    finally:
        os.close(directory_descriptor)

    try:
        metadata = os.fstat(descriptor)

        if (
            not stat.S_ISREG(metadata.st_mode)
            or metadata.st_nlink != 1
            or metadata.st_uid != os.geteuid()
        ):
            raise OSError("Unsafe application storage file.")

        os.fchmod(descriptor, 0o600)
    except BaseException:
        os.close(descriptor)
        raise

    return descriptor


def read_private_text(file_path: Path) -> str:
    """Read an application-owned UTF-8 file securely."""
    if os.name != "posix":
        return file_path.read_text(encoding="utf-8")

    with open(
        file_path,
        mode="r",
        encoding="utf-8",
        opener=_open_private_file,
    ) as stream:
        return stream.read()


def secure_existing_file(file_path: Path) -> None:
    """Validate and secure an existing application-owned file."""
    if os.name != "posix":
        return

    try:
        descriptor = _open_private_file(
            file_path,
            os.O_RDONLY,
        )
    except FileNotFoundError:
        return

    os.close(descriptor)