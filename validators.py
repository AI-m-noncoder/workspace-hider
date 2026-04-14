"""Validation and normalisation utilities.

Kept free of app-level imports so it can be used anywhere in the codebase
without circular dependency risk.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

log = logging.getLogger("workspace_launcher.validators")

# Schemes accepted as valid URLs
_VALID_SCHEMES = {"http", "https", "ftp", "ftps"}

# Keys that pynput wraps in angle-brackets
_MODIFIER_KEYS = {
    "cmd", "ctrl", "control", "alt", "option", "shift",
    "win", "windows", "super",
    "esc", "escape", "tab", "space", "enter", "return",
    "backspace", "delete", "insert", "home", "end",
    "page_up", "page_down", "up", "down", "left", "right",
    "num_lock", "caps_lock", "scroll_lock", "print_screen",
    "pause", "menu",
}


# ---------------------------------------------------------------------------
# URL
# ---------------------------------------------------------------------------

def is_valid_url(url: str) -> bool:
    """Return True if *url* has a recognised scheme and a non-empty netloc.

    Args:
        url: URL string to validate.

    Returns:
        True when the URL appears valid, False otherwise.
    """
    try:
        parsed = urlparse(url.strip())
        return parsed.scheme in _VALID_SCHEMES and bool(parsed.netloc)
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Filesystem paths
# ---------------------------------------------------------------------------

def resolve_path(path_str: str) -> Path:
    """Expand '~' and resolve *path_str* to an absolute Path.

    Args:
        path_str: Path string, possibly with a leading tilde or relative parts.

    Returns:
        Resolved absolute Path object.
    """
    return Path(path_str).expanduser().resolve()


def path_exists(path_str: str) -> bool:
    """Return True if the resolved path exists on the filesystem.

    Args:
        path_str: Path string to check.

    Returns:
        True if the path exists.
    """
    try:
        return resolve_path(path_str).exists()
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Action validation
# ---------------------------------------------------------------------------

def validate_action(action_type: str, value: object) -> tuple[bool, Optional[str]]:
    """Validate an action value according to its type.

    Path existence is checked as a warning only — the path may be created or
    mounted later. URL format is a hard error.

    Args:
        action_type: String value of ActionType enum.
        value:       The action's value field.

    Returns:
        ``(True, None)`` when valid; ``(False, message)`` when invalid.
    """
    if action_type == "open_url":
        if not isinstance(value, str):
            return False, "URL must be a string"
        if not is_valid_url(value):
            return False, f"Invalid URL: {value!r}"

    elif action_type == "open_urls":
        if not isinstance(value, list):
            return False, "open_urls value must be a list of strings"
        for url in value:
            if not is_valid_url(str(url)):
                return False, f"Invalid URL in list: {url!r}"

    elif action_type in ("open_folder", "open_file"):
        if not isinstance(value, str):
            return False, "Path must be a string"
        if not path_exists(str(value)):
            log.warning("Path does not exist (may exist at run time): %s", value)

    elif action_type == "open_app":
        if not isinstance(value, str) or not str(value).strip():
            return False, "App name/path must be a non-empty string"

    elif action_type == "sleep":
        try:
            ms = float(value)  # type: ignore[arg-type]
            if ms < 0:
                return False, "Sleep duration must be >= 0 ms"
        except (TypeError, ValueError):
            return False, f"Sleep value must be a number, got: {value!r}"

    return True, None


# ---------------------------------------------------------------------------
# Hotkey normalisation
# ---------------------------------------------------------------------------

def normalize_hotkey(hotkey_str: str) -> str:
    """Convert a config-style hotkey string to pynput GlobalHotKeys format.

    Config format  →  pynput format
    ``ctrl+alt+m`` →  ``<ctrl>+<alt>+m``
    ``cmd+shift+w`` → ``<cmd>+<shift>+w``
    ``f5``          → ``<f5>``

    Args:
        hotkey_str: Hotkey in human-readable config format.

    Returns:
        Hotkey string ready for pynput's GlobalHotKeys mapping.
    """
    parts = hotkey_str.lower().split("+")
    normalised: list[str] = []

    for raw_part in parts:
        part = raw_part.strip()
        if not part:
            continue

        # Function keys (f1–f20)
        if len(part) >= 2 and part[0] == "f" and part[1:].isdigit():
            normalised.append(f"<{part}>")
        # Known modifier / special keys
        elif part in _MODIFIER_KEYS:
            normalised.append(f"<{part}>")
        # Single printable character
        elif len(part) == 1:
            normalised.append(part)
        # Anything else — wrap in angle brackets (e.g. 'media_play_pause')
        else:
            normalised.append(f"<{part}>")

    return "+".join(normalised)
