import logging
import os
import stat
from logging.handlers import RotatingFileHandler

import pytest

from socialflow.infrastructure.logging_config import (
    configure_fallback_logging,
    configure_logging,
)


def test_configure_logging_creates_log_file(tmp_path) -> None:
    log_directory = tmp_path / "logs"

    log_file = configure_logging(log_directory)

    assert log_directory.is_dir()
    assert log_file.exists()


def test_configure_logging_writes_application_errors(tmp_path) -> None:
    log_file = configure_logging(tmp_path / "logs")

    logger = logging.getLogger(
        "socialflow.modules.posts.services.publish_post"
    )

    logger.error("Publishing failed: ConnectionError")

    for handler in logging.getLogger("socialflow").handlers:
        handler.flush()

    content = log_file.read_text(encoding="utf-8")

    assert "Publishing failed: ConnectionError" in content


def test_configure_logging_avoids_duplicate_handlers(tmp_path) -> None:
    log_directory = tmp_path / "logs"

    configure_logging(log_directory)
    configure_logging(log_directory)

    logger = logging.getLogger("socialflow")

    matching_handlers = [
        handler
        for handler in logger.handlers
        if isinstance(handler, RotatingFileHandler)
        and handler.baseFilename == str(
            (log_directory / "socialflow.log").resolve()
        )
    ]

    assert len(matching_handlers) == 1

def test_configure_logging_replaces_handler_when_directory_changes(
    tmp_path,
) -> None:
    """Switching log directories must close the previous file handler."""
    first_directory = tmp_path / "first" / "logs"
    second_directory = tmp_path / "second" / "logs"

    first_log = configure_logging(first_directory)

    logger = logging.getLogger("socialflow")

    first_handler = next(
        handler
        for handler in logger.handlers
        if isinstance(handler, RotatingFileHandler)
        and handler.baseFilename == str(first_log.resolve())
    )

    second_log = configure_logging(second_directory)

    active_handlers = [
        handler
        for handler in logger.handlers
        if isinstance(handler, RotatingFileHandler)
    ]

    assert len(active_handlers) == 1
    assert active_handlers[0].baseFilename == str(
        second_log.resolve()
    )

    assert first_handler not in logger.handlers
    assert first_handler.stream is None

def test_fallback_logging_avoids_duplicate_stream_handlers(
    capsys,
) -> None:
    """Repeated fallback configuration must not duplicate warnings."""
    logger = logging.getLogger("socialflow")

    original_handlers = logger.handlers[:]
    original_level = logger.level

    try:
        logger.handlers = []

        configure_fallback_logging()
        configure_fallback_logging()

        logger.warning("Fallback diagnostic test")

        captured = capsys.readouterr()

        assert captured.err.count("Fallback diagnostic test") == 1

    finally:
        for handler in logger.handlers[:]:
            if handler not in original_handlers:
                logger.removeHandler(handler)
                handler.close()

        logger.handlers = original_handlers
        logger.setLevel(original_level)

def test_file_logging_removes_fallback_handler(
    tmp_path,
) -> None:
    """Successful file logging removes the temporary terminal fallback."""
    logger = logging.getLogger("socialflow")

    original_handlers = logger.handlers[:]
    original_level = logger.level

    try:
        logger.handlers = []

        configure_fallback_logging()

        fallback_handlers = [
            handler
            for handler in logger.handlers
            if getattr(handler, "_socialflow_fallback", False)
        ]

        assert len(fallback_handlers) == 1

        log_file = configure_logging(tmp_path / "logs")

        assert log_file.is_file()

        assert not any(
            getattr(handler, "_socialflow_fallback", False)
            for handler in logger.handlers
        )

        assert any(
            isinstance(handler, RotatingFileHandler)
            for handler in logger.handlers
        )

    finally:
        for handler in logger.handlers[:]:
            if handler not in original_handlers:
                logger.removeHandler(handler)
                handler.close()

        logger.handlers = original_handlers
        logger.setLevel(original_level)

def test_fallback_logging_preserves_external_stream_handlers() -> None:
    """Fallback logging must not replace external logging handlers."""
    logger = logging.getLogger("socialflow")

    original_handlers = logger.handlers[:]
    original_level = logger.level

    try:
        logger.handlers = []

        external_handler = logging.StreamHandler()
        logger.addHandler(external_handler)

        configure_fallback_logging()
        configure_fallback_logging()

        fallback_handlers = [
            handler
            for handler in logger.handlers
            if getattr(handler, "_socialflow_fallback", False)
        ]

        assert len(fallback_handlers) == 1
        assert external_handler in logger.handlers

    finally:
        for handler in logger.handlers[:]:
            if handler not in original_handlers:
                logger.removeHandler(handler)
                handler.close()

        logger.handlers = original_handlers
        logger.setLevel(original_level)

@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem permissions required",
)
def test_configure_logging_creates_private_directory_and_file(
    tmp_path,
) -> None:
    log_directory = tmp_path / "logs"

    previous_umask = os.umask(0o022)

    try:
        log_file = configure_logging(log_directory)
    finally:
        os.umask(previous_umask)

    assert stat.S_IMODE(log_directory.stat().st_mode) == 0o700
    assert stat.S_IMODE(log_file.stat().st_mode) == 0o600


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem permissions required",
)
def test_configure_logging_secures_existing_log_file(
    tmp_path,
) -> None:
    log_directory = tmp_path / "logs"
    log_directory.mkdir(mode=0o755)
    log_directory.chmod(0o755)

    log_file = log_directory / "socialflow.log"
    log_file.write_text("Existing diagnostic\n", encoding="utf-8")
    log_file.chmod(0o644)

    result = configure_logging(log_directory)

    assert result == log_file
    assert stat.S_IMODE(log_directory.stat().st_mode) == 0o700
    assert stat.S_IMODE(log_file.stat().st_mode) == 0o600
    assert "Existing diagnostic" in log_file.read_text(
        encoding="utf-8"
    )


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem permissions required",
)
def test_log_rotation_preserves_private_permissions(
    tmp_path,
) -> None:
    log_file = configure_logging(tmp_path / "logs")

    logger = logging.getLogger("socialflow")

    handler = next(
        handler
        for handler in logger.handlers
        if isinstance(handler, RotatingFileHandler)
        and handler.baseFilename == str(log_file.resolve())
    )

    previous_umask = os.umask(0o022)

    try:
        handler.doRollover()
    finally:
        os.umask(previous_umask)

    backup_file = log_file.with_name(f"{log_file.name}.1")

    assert backup_file.is_file()
    assert stat.S_IMODE(log_file.stat().st_mode) == 0o600
    assert stat.S_IMODE(backup_file.stat().st_mode) == 0o600

@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem permissions required",
)
@pytest.mark.parametrize("backup_number", [1, 2, 3])
def test_configure_logging_secures_existing_backup(
    tmp_path,
    backup_number,
) -> None:
    log_directory = tmp_path / "logs"
    log_directory.mkdir()

    backup_file = (
        log_directory / f"socialflow.log.{backup_number}"
    )
    backup_file.write_text(
        "Historical diagnostic\n",
        encoding="utf-8",
    )
    backup_file.chmod(0o644)

    configure_logging(log_directory)

    assert stat.S_IMODE(backup_file.stat().st_mode) == 0o600
    assert backup_file.read_text(
        encoding="utf-8"
    ) == "Historical diagnostic\n"


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem permissions required",
)
def test_repeated_configuration_restores_private_permissions(
    tmp_path,
) -> None:
    log_directory = tmp_path / "logs"
    log_file = configure_logging(log_directory)

    log_directory.chmod(0o755)
    log_file.chmod(0o644)

    result = configure_logging(log_directory)

    assert result == log_file
    assert stat.S_IMODE(log_directory.stat().st_mode) == 0o700
    assert stat.S_IMODE(log_file.stat().st_mode) == 0o600

    matching_handlers = [
        handler
        for handler in logging.getLogger("socialflow").handlers
        if isinstance(handler, RotatingFileHandler)
        and handler.baseFilename == str(log_file.resolve())
    ]

    assert len(matching_handlers) == 1

@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
def test_configure_logging_rejects_symlink_directory(
    tmp_path,
) -> None:
    external_directory = tmp_path / "external"
    external_directory.mkdir()
    external_directory.chmod(0o755)

    log_directory = tmp_path / "logs"
    log_directory.symlink_to(
        external_directory,
        target_is_directory=True,
    )

    with pytest.raises(OSError):
        configure_logging(log_directory)

    assert log_directory.is_symlink()
    assert stat.S_IMODE(
        external_directory.stat().st_mode
    ) == 0o755
    assert list(external_directory.iterdir()) == []


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
def test_configure_logging_rejects_dangling_directory_symlink(
    tmp_path,
) -> None:
    missing_directory = tmp_path / "missing"
    log_directory = tmp_path / "logs"

    log_directory.symlink_to(
        missing_directory,
        target_is_directory=True,
    )

    with pytest.raises(OSError):
        configure_logging(log_directory)

    assert log_directory.is_symlink()
    assert not missing_directory.exists()

@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
@pytest.mark.parametrize(
    "filename",
    [
        "socialflow.log",
        "socialflow.log.1",
        "socialflow.log.2",
        "socialflow.log.3",
    ],
)
@pytest.mark.parametrize("link_type", ["symlink", "hardlink"])
def test_configure_logging_rejects_unsafe_log_links(
    tmp_path,
    filename,
    link_type,
) -> None:
    log_directory = tmp_path / "logs"
    log_directory.mkdir()

    external_file = tmp_path / "external.txt"
    external_file.write_text(
        "Unrelated content\n",
        encoding="utf-8",
    )
    external_file.chmod(0o644)

    unsafe_file = log_directory / filename

    if link_type == "symlink":
        unsafe_file.symlink_to(external_file)
    else:
        os.link(external_file, unsafe_file)

    with pytest.raises(OSError):
        configure_logging(log_directory)

    assert unsafe_file.exists()
    assert external_file.read_text(
        encoding="utf-8"
    ) == "Unrelated content\n"
    assert stat.S_IMODE(
        external_file.stat().st_mode
    ) == 0o644


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
@pytest.mark.parametrize(
    "filename",
    [
        "socialflow.log",
        "socialflow.log.1",
        "socialflow.log.2",
        "socialflow.log.3",
    ],
)
def test_configure_logging_rejects_fifo(
    tmp_path,
    filename,
) -> None:
    log_directory = tmp_path / "logs"
    log_directory.mkdir()

    fifo_path = log_directory / filename
    os.mkfifo(fifo_path, 0o600)

    with pytest.raises(OSError):
        configure_logging(log_directory)

    assert stat.S_ISFIFO(fifo_path.lstat().st_mode)

@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
@pytest.mark.parametrize("link_type", ["symlink", "hardlink"])
def test_log_handler_rejects_unsafe_reopening(
    tmp_path,
    link_type,
) -> None:
    log_file = configure_logging(tmp_path / "logs")

    handler = next(
        handler
        for handler in logging.getLogger("socialflow").handlers
        if isinstance(handler, RotatingFileHandler)
        and handler.baseFilename == str(log_file.resolve())
    )

    handler.close()

    log_file.unlink()

    external_file = tmp_path / "external.txt"
    external_file.write_text(
        "Unrelated content\n",
        encoding="utf-8",
    )
    external_file.chmod(0o644)

    if link_type == "symlink":
        log_file.symlink_to(external_file)
    else:
        os.link(external_file, log_file)

    with pytest.raises(OSError):
        with handler._open() as stream:
            stream.write("Unexpected log entry\n")

    assert external_file.read_text(
        encoding="utf-8"
    ) == "Unrelated content\n"

    assert stat.S_IMODE(
        external_file.stat().st_mode
    ) == 0o644

@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
def test_log_handler_rejects_fifo_reopening(tmp_path) -> None:
    log_file = configure_logging(tmp_path / "logs")

    handler = next(
        handler
        for handler in logging.getLogger("socialflow").handlers
        if isinstance(handler, RotatingFileHandler)
        and handler.baseFilename == str(log_file.resolve())
    )

    handler.close()
    log_file.unlink()

    os.mkfifo(log_file, 0o600)

    with pytest.raises(OSError):
        with handler._open():
            pass

    assert stat.S_ISFIFO(log_file.lstat().st_mode)


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
@pytest.mark.parametrize("backup_number", [1, 2, 3])
@pytest.mark.parametrize("link_type", ["symlink", "hardlink"])
def test_log_rotation_rejects_unsafe_backup(
    tmp_path,
    backup_number,
    link_type,
) -> None:
    log_file = configure_logging(tmp_path / "logs")

    handler = next(
        handler
        for handler in logging.getLogger("socialflow").handlers
        if isinstance(handler, RotatingFileHandler)
        and handler.baseFilename == str(log_file.resolve())
    )

    external_file = tmp_path / "external.txt"
    external_file.write_text(
        "Unrelated content\n",
        encoding="utf-8",
    )
    external_file.chmod(0o644)

    backup_file = log_file.with_name(
        f"{log_file.name}.{backup_number}"
    )

    if link_type == "symlink":
        backup_file.symlink_to(external_file)
    else:
        os.link(external_file, backup_file)

    original_content = log_file.read_bytes()

    with pytest.raises(OSError):
        handler.doRollover()

    assert backup_file.exists()
    assert log_file.read_bytes() == original_content

    assert external_file.read_text(
        encoding="utf-8"
    ) == "Unrelated content\n"

    assert stat.S_IMODE(
        external_file.stat().st_mode
    ) == 0o644