"""macOS-specific launcher.

All operations delegate to the macOS ``open`` command, which handles URLs,
.app bundles, folders, and arbitrary files natively.
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Optional

from logger import get_logger
from launcher.base_launcher import BaseLauncher

log = get_logger("launcher.macos")


class MacOSLauncher(BaseLauncher):
    """Launcher that uses the macOS ``open`` CLI command.

    ``open`` is available on every macOS installation and is the recommended
    way to launch documents, folders, URLs, and applications from a script.

    Raises:
        This class never raises — all errors are logged and surfaced as
        a ``False`` return value.
    """

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def open_url(self, url: str) -> bool:
        """Open *url* with the default browser via ``open <url>``.

        Args:
            url: Valid URL string.

        Returns:
            True when ``open`` exits with code 0.
        """
        log.debug("open_url: %s", url)
        return self._run(url)

    def open_app(
        self,
        app_name_or_path: str,
        args: Optional[list[str]] = None,
    ) -> bool:
        """Launch an application by name or path.

        * If *app_name_or_path* ends in ``.app`` and exists on disk the full
          path is passed directly to ``open``.
        * Otherwise ``open -a "App Name"`` is used so Spotlight search applies.

        Args:
            app_name_or_path: Application name or ``.app`` bundle path.
            args:             Arguments forwarded after ``--args``.

        Returns:
            True on success.
        """
        path = Path(app_name_or_path).expanduser()

        if path.suffix.lower() == ".app" and path.exists():
            extra = [str(path)]
        else:
            extra = ["-a", app_name_or_path]

        if args:
            extra += ["--args"] + args

        log.debug("open_app: %s (extra=%s)", app_name_or_path, extra)
        return self._run(*extra)

    def open_folder(self, folder_path: str) -> bool:
        """Open *folder_path* in Finder.

        Args:
            folder_path: Absolute path to the directory.

        Returns:
            True on success.
        """
        resolved = str(Path(folder_path).expanduser().resolve())
        log.debug("open_folder: %s", resolved)
        return self._run(resolved)

    def open_file(self, file_path: str) -> bool:
        """Open *file_path* with its default application.

        Args:
            file_path: Absolute path to the file.

        Returns:
            True on success.
        """
        resolved = str(Path(file_path).expanduser().resolve())
        log.debug("open_file: %s", resolved)
        return self._run(resolved)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _run(self, *extra_args: str) -> bool:
        """Execute ``open <extra_args>`` as a subprocess.

        Args:
            extra_args: Arguments appended after the ``open`` binary name.

        Returns:
            True when the process exits with code 0.
        """
        cmd = ["open"] + list(extra_args)
        log.debug("subprocess: %s", cmd)
        try:
            result = subprocess.run(
                cmd,
                check=False,
                capture_output=True,
                text=True,
                timeout=15,
            )
            if result.returncode != 0:
                log.error(
                    "'open' exited with %d: %s",
                    result.returncode,
                    result.stderr.strip(),
                )
                return False
            return True
        except subprocess.TimeoutExpired:
            log.error("'open' timed out for args: %s", extra_args)
            return False
        except FileNotFoundError:
            log.error("'open' binary not found — is this macOS?")
            return False
        except OSError as exc:
            log.error("OSError running 'open': %s", exc)
            return False
