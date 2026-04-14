"""Windows-specific launcher.

Uses Python-native APIs (``os.startfile``, ``webbrowser``) for simple cases
and ``subprocess.Popen`` for executables that need arguments.
"""
from __future__ import annotations

import os
import subprocess
import sys
import webbrowser
from pathlib import Path
from typing import Optional

from logger import get_logger
from launcher.base_launcher import BaseLauncher

log = get_logger("launcher.windows")

# Windows-only process creation flags
_DETACHED = getattr(subprocess, "DETACHED_PROCESS", 0)
_NEW_GROUP = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
_CREATE_FLAGS = _DETACHED | _NEW_GROUP


class WindowsLauncher(BaseLauncher):
    """Launcher implementation for Windows.

    Strategy:
    * URLs  → ``webbrowser.open()`` (honours the default browser setting)
    * Folders / files → ``os.startfile()`` (Shell association lookup)
    * Executables (``*.exe``) or named programs → ``subprocess.Popen``
    """

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def open_url(self, url: str) -> bool:
        """Open *url* with the default browser.

        Args:
            url: Valid URL string.

        Returns:
            True on success.
        """
        log.debug("open_url: %s", url)
        try:
            webbrowser.open(url)
            return True
        except Exception as exc:
            log.error("Failed to open URL '%s': %s", url, exc)
            return False

    def open_app(
        self,
        app_name_or_path: str,
        args: Optional[list[str]] = None,
    ) -> bool:
        """Launch a Windows application.

        Attempts ``subprocess.Popen`` first for full control over arguments.
        Falls back to a shell-mediated launch for names that rely on PATH.

        Args:
            app_name_or_path: Executable path (``C:\\...\\app.exe``) or a
                              plain name resolvable via PATH (e.g. ``notepad``).
            args:             Optional list of command-line arguments.

        Returns:
            True on success.
        """
        log.debug("open_app: %s args=%s", app_name_or_path, args)
        path = Path(app_name_or_path).expanduser()
        target = str(path) if path.is_absolute() else app_name_or_path
        return self._popen(target, args)

    def open_folder(self, folder_path: str) -> bool:
        """Open *folder_path* in Windows Explorer.

        Args:
            folder_path: Absolute path to the directory.

        Returns:
            True on success.
        """
        resolved = str(Path(folder_path).expanduser().resolve())
        log.debug("open_folder: %s", resolved)
        return self._startfile(resolved)

    def open_file(self, file_path: str) -> bool:
        """Open *file_path* with its default application.

        Args:
            file_path: Absolute path to the file.

        Returns:
            True on success.
        """
        resolved = str(Path(file_path).expanduser().resolve())
        log.debug("open_file: %s", resolved)
        return self._startfile(resolved)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _startfile(self, path: str) -> bool:
        """Use ``os.startfile`` to open *path* with its Shell association.

        Args:
            path: Absolute path string.

        Returns:
            True on success.
        """
        try:
            os.startfile(path)  # type: ignore[attr-defined]
            return True
        except AttributeError:
            log.error("os.startfile is not available on this platform.")
            return False
        except OSError as exc:
            log.error("os.startfile failed for '%s': %s", path, exc)
            return False

    def _popen(self, target: str, args: Optional[list[str]]) -> bool:
        """Launch *target* as a detached process.

        Tries a direct ``Popen`` first; if the executable is not found
        retries with ``shell=True`` so PATH and file associations apply.

        Args:
            target: Executable path or name.
            args:   Extra arguments.

        Returns:
            True on success.
        """
        cmd = [target] + (args or [])
        log.debug("Popen: %s", cmd)
        try:
            subprocess.Popen(
                cmd,
                shell=False,
                close_fds=True,
                creationflags=_CREATE_FLAGS,
            )
            return True
        except FileNotFoundError:
            log.debug("Direct Popen failed for '%s' — retrying via shell.", target)
            try:
                subprocess.Popen(cmd, shell=True)
                return True
            except Exception as exc2:
                log.error("Shell Popen also failed for '%s': %s", target, exc2)
                return False
        except OSError as exc:
            log.error("OSError launching '%s': %s", target, exc)
            return False
