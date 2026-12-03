"""Desktop logging with a strict no-content policy.

The API already disables uvicorn access logs in desktop mode. This module adds
one rotating application log for lifecycle and bridge events. Never log a
search query, note path or note content: path names are user content too.
"""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


class PrivacyFilter(logging.Filter):
    """Keep user queries and folder paths out of desktop log files.

    The engine's diagnostic messages are useful in development, but several
    include the raw query or folder path. The desktop build promises not to
    log either, so redact the whole message and its arguments rather than
    trying to parse each format string. The exception type is kept implicit in
    the redacted line; drop the traceback because it can contain generated
    SQL or file paths too.
    """

    SENSITIVE_MARKERS = (
        "query",
        "folder",
        "fts5 rejected",
        "re-index failed",
        "indexing failed",
        "startup failed",
        "window size",
    )

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage().lower()
        if any(marker in message for marker in self.SENSITIVE_MARKERS):
            record.msg = "A search/index operation failed; details redacted from the desktop log."
            record.args = ()
            record.exc_info = None
            record.exc_text = None
            record.stack_info = None
        return True


def configure_logging(log_path: Path, *, debug: bool = False) -> logging.Logger:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    root.setLevel(logging.DEBUG if debug else logging.INFO)

    target = str(log_path.resolve())
    for handler in root.handlers:
        if isinstance(handler, RotatingFileHandler) and handler.baseFilename == target:
            return logging.getLogger("minisearch.desktop")

    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        log_path,
        maxBytes=512_000,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.DEBUG if debug else logging.INFO)
    file_handler.addFilter(PrivacyFilter())
    root.addHandler(file_handler)

    if debug:
        stream = logging.StreamHandler()
        stream.setFormatter(formatter)
        stream.setLevel(logging.DEBUG)
        stream.addFilter(PrivacyFilter())
        root.addHandler(stream)

    return logging.getLogger("minisearch.desktop")
