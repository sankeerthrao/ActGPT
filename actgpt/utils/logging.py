"""Structured logging setup using *structlog*.

Provides coloured, timestamped console output and optional file logging.
"""

from __future__ import annotations

import logging
import sys
from typing import Optional

import structlog


def _add_module_name(
    logger: logging.Logger,  # noqa: ARG001
    method_name: str,  # noqa: ARG001
    event_dict: dict,
) -> dict:
    """Structlog processor that injects ``module`` into every log event."""
    record: logging.LogRecord | None = event_dict.get("_record")
    if record is not None:
        event_dict["module"] = record.module
    else:
        event_dict.setdefault("module", "unknown")
    return event_dict


def setup_logging(
    level: str = "INFO",
    log_file: Optional[str] = None,
) -> None:
    """Configure structured logging for the entire application.

    Parameters:
        level: Root log level (e.g. ``"DEBUG"``, ``"INFO"``, ``"WARNING"``).
        log_file: If provided, logs are *also* written to this file path.
    """
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    # -- stdlib logging root setup ----------------------------------------
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)

    # Remove any pre-existing handlers to avoid duplicate output.
    root_logger.handlers.clear()

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    root_logger.addHandler(console_handler)

    # Optional file handler
    if log_file:
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(numeric_level)
        root_logger.addHandler(file_handler)

    # -- structlog configuration ------------------------------------------
    shared_processors: list = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        _add_module_name,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
    ]

    structlog.configure(
        processors=[
            *shared_processors,
            # Use the stdlib integration so events flow through
            # standard logging handlers (console + file).
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # Attach a ProcessorFormatter to each handler so structlog events are
    # rendered nicely.
    formatter = structlog.stdlib.ProcessorFormatter(
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.dev.ConsoleRenderer(colors=True),
        ],
    )

    for handler in root_logger.handlers:
        handler.setFormatter(formatter)
