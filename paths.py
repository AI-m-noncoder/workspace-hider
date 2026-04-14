"""Cross-platform path resolution for bundled and development modes.

When running as a PyInstaller .app bundle:
  - User data (config, logs) → ~/Library/Application Support/WorkspaceLauncher/
  - Bundled assets (models)  → inside the bundle (sys._MEIPASS)

When running from source:
  - Everything stays in the project directory.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def is_frozen() -> bool:
    """Return True when running inside a PyInstaller bundle."""
    return getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")


def bundle_dir() -> Path:
    """Root of the PyInstaller bundle (or project dir in dev mode)."""
    if is_frozen():
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).parent


def user_data_dir() -> Path:
    """Writable directory for config.json and workspace_launcher.log.

    macOS : ~/Library/Application Support/WorkspaceLauncher/
    Windows: %APPDATA%/WorkspaceLauncher/
    Other  : ~/.workspace_launcher/
    """
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "WorkspaceLauncher"
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home())) / "WorkspaceLauncher"
    else:
        base = Path.home() / ".workspace_launcher"
    base.mkdir(parents=True, exist_ok=True)
    return base


def default_config_path() -> Path:
    """Path to config.json — writable in both dev and bundled modes."""
    if is_frozen():
        return user_data_dir() / "config.json"
    return Path(__file__).parent / "config.json"


def default_log_path() -> str:
    """Path to the log file."""
    if is_frozen():
        return str(user_data_dir() / "workspace_launcher.log")
    return "workspace_launcher.log"


def models_dir() -> Path:
    """Directory that contains Vosk model subfolders."""
    if is_frozen():
        # Models bundled inside the .app
        return bundle_dir() / "models"
    return Path(__file__).parent / "models"
