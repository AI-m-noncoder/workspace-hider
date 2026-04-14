"""Abstract base class that all platform launchers must implement.

All platform differences are hidden behind this interface so the rest of
the application is OS-agnostic.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional


class BaseLauncher(ABC):
    """Defines the interface for opening resources on the host OS.

    Concrete subclasses (MacOSLauncher, WindowsLauncher) translate each
    operation into the appropriate OS-level command.
    """

    @abstractmethod
    def open_url(self, url: str) -> bool:
        """Open *url* in the user's default browser.

        Args:
            url: A valid http/https/ftp URL string.

        Returns:
            True when the OS accepted the launch request, False on error.
        """
        ...

    @abstractmethod
    def open_app(
        self,
        app_name_or_path: str,
        args: Optional[list[str]] = None,
    ) -> bool:
        """Launch a desktop application.

        Args:
            app_name_or_path: Application name (e.g. ``'Google Chrome'``) or
                              an absolute path to the executable / ``.app`` bundle.
            args:             Optional list of arguments to pass to the process.

        Returns:
            True on success.
        """
        ...

    @abstractmethod
    def open_folder(self, folder_path: str) -> bool:
        """Open *folder_path* in the system file manager.

        Args:
            folder_path: Absolute path to the directory.

        Returns:
            True on success.
        """
        ...

    @abstractmethod
    def open_file(self, file_path: str) -> bool:
        """Open *file_path* with its default associated application.

        Args:
            file_path: Absolute path to the file.

        Returns:
            True on success.
        """
        ...

    def open_urls(self, urls: list[str]) -> list[bool]:
        """Open multiple URLs sequentially, returning one bool per URL.

        The default implementation delegates to :meth:`open_url` for each
        URL. Subclasses may override for batched behaviour.

        Args:
            urls: List of URL strings to open.

        Returns:
            List of booleans in the same order as *urls*.
        """
        return [self.open_url(url) for url in urls]
