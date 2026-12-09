import logging
import os
import stat
from logging.handlers import RotatingFileHandler
from pathlib import Path


LOGGER_NAME = "socialflow"
LOG_FILENAME = "socialflow.log"

MAX_LOG_SIZE = 2 * 1024 * 1024
BACKUP_COUNT = 3


class _PrivateRotatingFileHandler(RotatingFileHandler):
    """Preserve private log permissions when opening or rotating files."""

    def _open(self):
        if os.name != "posix":
            return super()._open()

        def private_opener(path: str, flags: int) -> int:
            descriptor = os.open(
                path,
                flags | os.O_NOFOLLOW | os.O_NONBLOCK,
                0o600,
            )

            try:
                metadata = os.fstat(descriptor)

                if (
                        not stat.S_ISREG(metadata.st_mode)
                        or metadata.st_nlink != 1
                        or metadata.st_uid != os.geteuid()
                ):
                    raise OSError("Unsafe application log file.")

                os.fchmod(descriptor, 0o600)
            except BaseException:
                os.close(descriptor)
                raise

            return descriptor

        return open(
            self.baseFilename,
            self.mode,
            encoding=self.encoding,
            errors=self.errors,
            opener=private_opener,
        )

    def doRollover(self) -> None:
        """Validate managed log files before rotating them."""
        if os.name == "posix":
            log_file = Path(self.baseFilename)

            _secure_existing_log_file(log_file)

            for backup_number in range(1, self.backupCount + 1):
                _secure_existing_log_file(
                    log_file.with_name(
                        f"{log_file.name}.{backup_number}"
                    )
                )

        super().doRollover()

def _prepare_log_directory(log_directory: Path) -> None:
    """Create and secure the application log directory."""
    log_directory.mkdir(
        mode=0o700,
        parents=True,
        exist_ok=True,
    )

    if os.name != "posix":
        return

    descriptor = os.open(
        log_directory,
        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
    )

    try:
        metadata = os.fstat(descriptor)

        if (
            not stat.S_ISDIR(metadata.st_mode)
            or metadata.st_uid != os.geteuid()
        ):
            raise OSError("Unsafe application log directory.")

        os.fchmod(descriptor, 0o700)
    finally:
        os.close(descriptor)


def _secure_existing_log_file(log_file: Path) -> None:
    """Restrict permissions on an existing regular log file."""
    if os.name != "posix":
        return

    try:
        descriptor = os.open(
            log_file,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
        )
    except FileNotFoundError:
        return

    try:
        metadata = os.fstat(descriptor)

        if (
            not stat.S_ISREG(metadata.st_mode)
            or metadata.st_nlink != 1
            or metadata.st_uid != os.geteuid()
        ):
            raise OSError("Unsafe application log file.")

        os.fchmod(descriptor, 0o600)
    finally:
        os.close(descriptor)


def configure_logging(log_directory: Path) -> Path:
    """Configure rotating application logs without duplicate handlers."""
    _prepare_log_directory(log_directory)

    log_file = log_directory / LOG_FILENAME

    _secure_existing_log_file(log_file)

    for backup_number in range(1, BACKUP_COUNT + 1):
        _secure_existing_log_file(
            log_file.with_name(
                f"{log_file.name}.{backup_number}"
            )
        )

    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)

    for handler in logger.handlers[:]:
        if not isinstance(handler, RotatingFileHandler):
            continue

        if Path(handler.baseFilename) == log_file.resolve():
            _remove_fallback_handlers(logger)
            return log_file

        logger.removeHandler(handler)
        handler.close()

    handler = _PrivateRotatingFileHandler(
        log_file,
        maxBytes=MAX_LOG_SIZE,
        backupCount=BACKUP_COUNT,
        encoding="utf-8",
    )

    handler.setLevel(logging.INFO)
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s | %(levelname)s | "
            "%(name)s | %(message)s"
        )
    )

    logger.addHandler(handler)
    _remove_fallback_handlers(logger)

    return log_file

def _remove_fallback_handlers(logger: logging.Logger) -> None:
    """Remove terminal fallback handlers after file logging recovers."""
    for handler in logger.handlers[:]:
        if not getattr(handler, "_socialflow_fallback", False):
            continue

        logger.removeHandler(handler)
        handler.close()

def configure_fallback_logging() -> None:
    """Configure terminal logging when persistent logging fails."""
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)

    for handler in logger.handlers:
        if getattr(handler, "_socialflow_fallback", False):
            return

    handler = logging.StreamHandler()
    handler._socialflow_fallback = True
    handler.setLevel(logging.WARNING)
    handler.setFormatter(
        logging.Formatter(
            "%(levelname)s | %(name)s | %(message)s"
        )
    )

    logger.addHandler(handler)