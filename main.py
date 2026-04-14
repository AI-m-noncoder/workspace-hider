#!/usr/bin/env python3
"""Workspace Launcher — entry point.

Initialises the AppController (config + hotkeys) then either starts the
Tkinter GUI window or drops into a headless background loop when --no-gui
is given.

Usage:
    python main.py
    python main.py --config ~/my_config.json
    python main.py --no-gui --log-level DEBUG
"""
from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

from logger import setup_logger
from app_controller import AppController
from paths import default_config_path, default_log_path


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="workspace-launcher",
        description="Launch preconfigured work contexts via global hotkeys.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=default_config_path(),
        metavar="PATH",
        help="Path to the JSON configuration file (default: config.json)",
    )
    parser.add_argument(
        "--no-gui",
        action="store_true",
        help="Run without a GUI window (hotkeys still work)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        metavar="LEVEL",
        help="Logging verbosity: DEBUG, INFO, WARNING, ERROR (default: INFO)",
    )
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    args = _parse_args()

    # Bootstrap a minimal logger before the config is read so that early
    # errors are always captured.
    setup_logger(default_log_path(), args.log_level)
    log = logging.getLogger("workspace_launcher.main")

    log.info("=" * 60)
    log.info("Workspace Launcher starting")
    log.info("Config: %s", args.config.resolve())
    log.info("=" * 60)

    controller = AppController(config_path=args.config)

    try:
        controller.start()
    except RuntimeError as exc:
        log.error("Startup failed: %s", exc)
        sys.exit(1)

    if args.no_gui:
        # Headless mode — stay alive until Ctrl+C
        log.info("Running in background mode (no GUI). Press Ctrl+C to exit.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            log.info("KeyboardInterrupt received — shutting down.")
    else:
        try:
            from gui.main_window import MainWindow
            window = MainWindow(controller)
            window.run()
        except Exception as exc:
            log.exception("GUI crashed: %s", exc)
        except KeyboardInterrupt:
            log.info("KeyboardInterrupt — shutting down.")

    controller.stop()
    log.info("Workspace Launcher stopped.")


if __name__ == "__main__":
    main()
