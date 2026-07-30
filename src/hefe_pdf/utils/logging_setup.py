from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from hefe_pdf.config import LOG_BACKUP_COUNT, LOG_MAX_BYTES
from hefe_pdf.utils.paths import log_directory

LOGGER_NAME = "hefe_pdf"


def configure_logging() -> logging.Logger:
    logger = logging.getLogger(LOGGER_NAME)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    logger.propagate = False

    try:
        directory = log_directory()
        directory.mkdir(parents=True, exist_ok=True)
        handler: logging.Handler = RotatingFileHandler(
            directory / "hefe-pdf.log",
            maxBytes=LOG_MAX_BYTES,
            backupCount=LOG_BACKUP_COUNT,
            encoding="utf-8",
        )
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s %(levelname)s %(name)s %(message)s",
                datefmt="%Y-%m-%dT%H:%M:%S",
            )
        )
    except OSError:
        handler = logging.NullHandler()

    logger.addHandler(handler)
    return logger
