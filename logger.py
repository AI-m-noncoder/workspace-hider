"""Logging configuration for Workspace Launcher.

Call setup_logger() once at startup; all other modules call get_logger().
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path


_FORMATTER = logging.Formatter(
    fmt="%(asctime)s [%(levelname)-8s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


def setup_logger(
    log_file: str = "workspace_launcher.log",
    level: str = "INFO",
) -> logging.Logger:
    """Configure the root 'workspace_launcher' logger.

    Creates both a rotating file handler and a console handler.
    Safe to call multiple times — duplicate handlers are not added.

    Args:
        log_file: Path to the log file. Parent directories are created if
                  they do not exist. Supports ~ expansion.
        level:    Logging level string (DEBUG, INFO, WARNING, ERROR).

    Returns:
        The configured root logger for this application.
    """
    log_path = Path(log_file).expanduser().resolve()
    log_path.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("workspace_launcher")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    # Guard against re-adding handlers on reload
    if logger.handlers:
        return logger

    # File handler — always UTF-8, append mode
    file_handler = logging.FileHandler(log_path, encoding="utf-8", mode="a")
    file_handler.setFormatter(_FORMATTER)
    logger.addHandler(file_handler)

    # Console handler — stdout so it does not mix with tracebacks on stderr
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(_FORMATTER)
    logger.addHandler(console_handler)

    logger.debug("Logger initialised → %s", log_path)
    return logger


def get_logger(name: str) -> logging.Logger:
    """Return a child logger of the root workspace_launcher logger.

    Args:
        name: Dot-separated suffix appended to 'workspace_launcher.'
              (e.g. 'config' → 'workspace_launcher.config').

    Returns:
        Named child logger.
    """
    return logging.getLogger(f"workspace_launcher.{name}")
