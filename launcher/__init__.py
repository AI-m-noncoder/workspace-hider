"""Launcher package — exports a factory function for the current OS.

Usage::

    from launcher import get_launcher
    launcher = get_launcher()
    launcher.open_url("https://example.com")
"""
from __future__ import annotations

import platform

from launcher.base_launcher import BaseLauncher
from logger import get_logger

log = get_logger("launcher")


def get_launcher() -> BaseLauncher:
    """Return the platform-appropriate BaseLauncher implementation.

    Detects the current OS at runtime using ``platform.system()`` and
    returns the matching subclass.

    Returns:
        A ready-to-use BaseLauncher subclass.

    Raises:
        RuntimeError: When running on an unsupported operating system.
    """
    system = platform.system()
    log.debug("Detected OS: %s", system)

    if system == "Darwin":
        from launcher.macos_launcher import MacOSLauncher
        return MacOSLauncher()

    if system == "Windows":
        from launcher.windows_launcher import WindowsLauncher
        return WindowsLauncher()

    raise RuntimeError(
        f"Unsupported operating system: '{system}'. "
        "Workspace Launcher supports macOS and Windows."
    )


__all__ = ["get_launcher", "BaseLauncher"]
