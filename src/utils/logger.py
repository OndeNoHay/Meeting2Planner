"""Structured logging configuration using structlog."""

import logging
import sys
from typing import Any

import structlog

from src.config import settings


def configure_logger() -> structlog.BoundLogger:
    """Configure and return a structured logger instance."""

    # Configure standard logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, settings.LOG_LEVEL.upper()),
    )

    # Configure structlog
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.StackInfoRenderer(),
            structlog.dev.set_exc_info,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.dev.ConsoleRenderer() if settings.LOG_LEVEL == "DEBUG"
            else structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, settings.LOG_LEVEL.upper())
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )

    return structlog.get_logger()


def sanitize_log_data(data: dict[str, Any]) -> dict[str, Any]:
    """Remove sensitive data from log entries.

    Args:
        data: Dictionary containing log data

    Returns:
        Sanitized dictionary safe for logging
    """
    sensitive_keys = {
        "token",
        "access_token",
        "refresh_token",
        "secret",
        "password",
        "client_secret",
        "authorization",
        "api_key",
    }

    sanitized = {}
    for key, value in data.items():
        key_lower = key.lower()
        if any(sensitive in key_lower for sensitive in sensitive_keys):
            sanitized[key] = "***REDACTED***"
        elif isinstance(value, dict):
            sanitized[key] = sanitize_log_data(value)
        elif isinstance(value, str) and len(value) > 1000:
            # Truncate very long strings (like transcripts)
            sanitized[key] = f"{value[:100]}... [truncated {len(value)} chars]"
        else:
            sanitized[key] = value

    return sanitized


# Global logger instance
logger = configure_logger()
