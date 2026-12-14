"""Structured logging setup avoiding secret and raw document leakage."""

import logging
import sys
from contextvars import ContextVar

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")
analysis_id_ctx: ContextVar[str] = ContextVar("analysis_id", default="-")


class ContextFilter(logging.Filter):
    """Attach request_id and analysis_id to log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_ctx.get("-")
        record.analysis_id = analysis_id_ctx.get("-")
        return True


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure root logger for VeriLens."""
    logger = logging.getLogger("verilens")
    if logger.handlers:
        return logger

    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | req=%(request_id)s | analysis=%(analysis_id)s | %(name)s | %(message)s"
    )
    handler.setFormatter(formatter)
    handler.addFilter(ContextFilter())

    logger.setLevel(level)
    logger.addHandler(handler)
    logger.propagate = False
    return logger


logger = configure_logging()
