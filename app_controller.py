"""Central application controller.

AppController is the top-level coordinator.  It owns the ConfigManager,
TriggerManager, ActionRunner, and Launcher, and exposes a clean API to the
GUI layer.  All background-thread safety is managed here.
"""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable, Optional

from action_runner import ActionResult, ActionRunner
from config_manager import ConfigManager
from launcher import get_launcher
from logger import get_logger, setup_logger
from models import AppConfig, ScenarioConfig
from trigger_manager import TriggerManager

log = get_logger("controller")


class AppController:
    """Orchestrates config, triggers, and action execution.

    The GUI interacts exclusively through this class — it never touches
    ConfigManager or TriggerManager directly.

    Args:
        config_path:         Path to the JSON configuration file.
        on_scenario_start:   Optional callback fired (from a worker thread)
                             just before a scenario starts executing.
        on_scenario_complete: Optional callback fired (from a worker thread)
                             after a scenario finishes executing.
    """

    def __init__(
        self,
        config_path: Path = Path("config.json"),
        on_scenario_start: Optional[Callable[[ScenarioConfig], None]] = None,
        on_scenario_complete: Optional[
            Callable[[ScenarioConfig, list[ActionResult]], None]
        ] = None,
    ) -> None:
        self.config_path = Path(config_path)
        self.on_scenario_start = on_scenario_start
        self.on_scenario_complete = on_scenario_complete

        self._config_manager = ConfigManager(config_path)
        self._launcher = get_launcher()
        self._action_runner = ActionRunner(self._launcher)
        self._trigger_manager = TriggerManager(on_trigger=self._handle_trigger)

        self._lock = threading.Lock()
        self._running_ids: set[str] = set()

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Load the config and start hotkey listeners.

        Should be called once from the main thread before the GUI loop.
        """
        cfg = self._config_manager.load()
        setup_logger(cfg.log_file, cfg.log_level)
        self._trigger_manager.register_scenarios(cfg.scenarios)
        self._trigger_manager.start()
        log.info(
            "AppController started. %d scenario(s) loaded.",
            len(cfg.scenarios),
        )

    def stop(self) -> None:
        """Stop all trigger listeners.  Safe to call multiple times."""
        self._trigger_manager.stop()
        log.info("AppController stopped.")

    # ------------------------------------------------------------------
    # Read access
    # ------------------------------------------------------------------

    @property
    def config(self) -> AppConfig:
        """Current application configuration."""
        return self._config_manager.config

    @property
    def scenarios(self) -> list[ScenarioConfig]:
        """Current list of scenarios (live reference, not a copy)."""
        return self._config_manager.config.scenarios

    # ------------------------------------------------------------------
    # Scenario mutations (GUI API)
    # ------------------------------------------------------------------

    def reload_config(self) -> None:
        """Reload the config from disk and restart trigger bindings."""
        cfg = self._config_manager.reload()
        self._trigger_manager.restart(cfg.scenarios)
        log.info("Config reloaded (%d scenarios).", len(cfg.scenarios))

    def add_scenario(self, scenario: ScenarioConfig) -> None:
        """Add a new scenario, persist to disk, and update hotkeys.

        Args:
            scenario: New scenario to add.
        """
        self._config_manager.add_scenario(scenario)
        self._trigger_manager.restart(self._config_manager.config.scenarios)

    def update_scenario(self, scenario: ScenarioConfig) -> bool:
        """Replace an existing scenario (matched by ID), persist, and restart hotkeys.

        Args:
            scenario: Updated scenario.

        Returns:
            True if found and updated, False if the ID did not exist.
        """
        ok = self._config_manager.update_scenario(scenario)
        if ok:
            self._trigger_manager.restart(self._config_manager.config.scenarios)
        return ok

    def remove_scenario(self, scenario_id: str) -> bool:
        """Delete a scenario by ID, persist, and restart hotkeys.

        Args:
            scenario_id: ID of the scenario to remove.

        Returns:
            True if removed, False if not found.
        """
        ok = self._config_manager.remove_scenario(scenario_id)
        if ok:
            self._trigger_manager.restart(self._config_manager.config.scenarios)
        return ok

    # ------------------------------------------------------------------
    # Manual trigger (from GUI "Run Now" button)
    # ------------------------------------------------------------------

    def trigger_scenario(self, scenario: ScenarioConfig) -> None:
        """Manually launch a scenario, bypassing the hotkey system.

        Args:
            scenario: The scenario to execute immediately.
        """
        log.info("Manual trigger for scenario '%s'.", scenario.name)
        self._handle_trigger(scenario)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _handle_trigger(self, scenario: ScenarioConfig) -> None:
        """Fire the scenario runner in a background thread.

        Prevents the same scenario from running concurrently if the user
        presses the hotkey twice before execution finishes.

        Args:
            scenario: The triggered scenario.
        """
        with self._lock:
            if scenario.id in self._running_ids:
                log.warning(
                    "Scenario '%s' is already running — ignoring duplicate trigger.",
                    scenario.name,
                )
                return
            self._running_ids.add(scenario.id)

        if self.on_scenario_start:
            try:
                self.on_scenario_start(scenario)
            except Exception as exc:
                log.warning("on_scenario_start callback raised: %s", exc)

        def _worker() -> None:
            try:
                results = self._action_runner.run_scenario(scenario)
                if self.on_scenario_complete:
                    try:
                        self.on_scenario_complete(scenario, results)
                    except Exception as exc:
                        log.warning("on_scenario_complete callback raised: %s", exc)
            finally:
                with self._lock:
                    self._running_ids.discard(scenario.id)

        thread = threading.Thread(
            target=_worker,
            name=f"run-{scenario.id}",
            daemon=True,
        )
        thread.start()
