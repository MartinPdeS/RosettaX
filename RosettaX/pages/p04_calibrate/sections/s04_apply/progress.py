"""Share transient export status between Dash requests and server workers."""

import logging
from contextlib import contextmanager, suppress
from pathlib import Path
from uuid import UUID

logger = logging.getLogger(__name__)


def _status_path(*, session: str, click: int) -> Path:
    """Locate a single page instance's export attempt."""
    return Path.home() / ".rosettax" / "export-progress" / f"{UUID(session).hex}-{int(click)}"


def read_status(*, session: str, click: int) -> str:
    """Read the latest complete message while the download is being prepared."""
    try:
        return _status_path(session=session, click=click).read_text(encoding="utf-8")
    except OSError:
        return "Waiting for export status…"


@contextmanager
def track_export(*, session: str, click: int):
    """Publish stage updates atomically and discard them after the export."""
    path = _status_path(session=session, click=click)
    temporary = path.with_suffix(".tmp")

    def publish(message: str) -> None:
        try:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            temporary.write_text(message, encoding="utf-8")
            temporary.replace(path)
        except OSError:
            logger.warning("Could not publish export progress.", exc_info=True)

    try:
        publish("Checking export inputs…")
        yield publish
    finally:
        with suppress(OSError):
            temporary.unlink(missing_ok=True)
            path.unlink(missing_ok=True)
