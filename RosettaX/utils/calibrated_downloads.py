"""Short-lived, file-backed transfers for calibrated FCS and ZIP downloads."""

import shutil
from contextlib import suppress
from pathlib import Path
from time import time
from uuid import UUID, uuid4

DOWNLOAD_LIFETIME_SECONDS = 3600


def stage_calibrated_download(*, payload: bytes, filename: str) -> UUID:
    """Stage completed export bytes privately and return their download token."""
    directory = Path.home() / ".rosettax" / "calibrated-downloads"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    cutoff = time() - DOWNLOAD_LIFETIME_SECONDS
    for previous in directory.iterdir():
        with suppress(FileNotFoundError, PermissionError):
            if previous.is_dir() and previous.stat().st_mtime < cutoff:
                shutil.rmtree(previous)

    token = uuid4()
    destination = directory / token.hex
    destination.mkdir(mode=0o700)
    try:
        (destination / Path(filename).name).write_bytes(payload)
    except OSError:
        shutil.rmtree(destination, ignore_errors=True)
        raise
    return token


def resolve_calibrated_download(*, token: UUID) -> Path | None:
    """Locate a completed export during its download and retry window."""
    directory = Path.home() / ".rosettax" / "calibrated-downloads" / token.hex
    try:
        if directory.stat().st_mtime >= time() - DOWNLOAD_LIFETIME_SECONDS:
            return next(directory.iterdir(), None)
    except FileNotFoundError:
        pass
    return None
