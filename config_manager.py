"""JSON configuration file management.

ConfigManager is the single source of truth for scenario data.  All reads
and writes go through this class so the GUI, the trigger manager, and the
action runner always see a consistent view.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Optional

from logger import get_logger
from models import AppConfig, ScenarioConfig

log = get_logger("config")

DEFAULT_CONFIG_PATH = Path("config.json")


class ConfigManager:
    """Load, save, and mutate the application JSON configuration.

    Writes a ``.json.bak`` backup alongside the live file before every save.

    Args:
        config_path: Path to the JSON configuration file.
    """

    def __init__(self, config_path: Path = DEFAULT_CONFIG_PATH) -> None:
        self.config_path: Path = Path(config_path).expanduser().resolve()
        self._config: Optional[AppConfig] = None

    # ------------------------------------------------------------------
    # Load / save
    # ------------------------------------------------------------------

    def load(self) -> AppConfig:
        """Load the configuration from disk.

        If the file does not exist a default empty config is created and
        persisted so the user has a template to edit.

        Returns:
            Parsed AppConfig instance.

        Raises:
            RuntimeError: When the file exists but cannot be parsed.
        """
        if not self.config_path.exists() or self.config_path.stat().st_size == 0:
            log.info("Config not found (or empty) at %s — creating default.", self.config_path)
            self._config = AppConfig(scenarios=[])
            self.save()
            return self._config

        try:
            with open(self.config_path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            self._config = AppConfig.from_dict(raw)
            log.info(
                "Loaded %d scenario(s) from %s",
                len(self._config.scenarios),
                self.config_path,
            )
            return self._config
        except (json.JSONDecodeError, KeyError, ValueError) as exc:
            log.error("Failed to parse config file: %s", exc)
            raise RuntimeError(f"Config file is invalid: {exc}") from exc

    def save(self) -> None:
        """Persist the current in-memory config to disk.

        Creates a `.json.bak` backup of the previous file before writing.

        Raises:
            RuntimeError: When no config has been loaded yet.
        """
        if self._config is None:
            raise RuntimeError("No config to save — call load() first.")

        if self.config_path.exists():
            backup = self.config_path.with_suffix(".json.bak")
            shutil.copy2(self.config_path, backup)

        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.config_path, "w", encoding="utf-8") as fh:
            json.dump(self._config.to_dict(), fh, indent=2, ensure_ascii=False)
        log.debug("Config saved → %s", self.config_path)

    def reload(self) -> AppConfig:
        """Discard the in-memory config and reload from disk.

        Returns:
            Freshly loaded AppConfig.
        """
        self._config = None
        return self.load()

    # ------------------------------------------------------------------
    # Property access
    # ------------------------------------------------------------------

    @property
    def config(self) -> AppConfig:
        """Return the current config, loading it lazily if necessary."""
        if self._config is None:
            return self.load()
        return self._config

    # ------------------------------------------------------------------
    # Scenario CRUD
    # ------------------------------------------------------------------

    def add_scenario(self, scenario: ScenarioConfig) -> None:
        """Append a scenario and persist.

        Args:
            scenario: The new scenario to add.
        """
        self.config.scenarios.append(scenario)
        self.save()
        log.info("Scenario added: '%s' (id=%s)", scenario.name, scenario.id)

    def remove_scenario(self, scenario_id: str) -> bool:
        """Remove a scenario by its ID and persist.

        Args:
            scenario_id: The ``id`` field of the scenario to remove.

        Returns:
            True if a scenario was removed, False if the ID was not found.
        """
        before = len(self.config.scenarios)
        self.config.scenarios = [
            s for s in self.config.scenarios if s.id != scenario_id
        ]
        if len(self.config.scenarios) < before:
            self.save()
            log.info("Scenario removed (id=%s).", scenario_id)
            return True
        log.warning("remove_scenario: id '%s' not found.", scenario_id)
        return False

    def update_scenario(self, scenario: ScenarioConfig) -> bool:
        """Replace an existing scenario with an updated version (matched by ID).

        Args:
            scenario: Updated scenario object.

        Returns:
            True if the scenario was found and updated, False otherwise.
        """
        for idx, existing in enumerate(self.config.scenarios):
            if existing.id == scenario.id:
                self.config.scenarios[idx] = scenario
                self.save()
                log.info("Scenario updated: '%s' (id=%s)", scenario.name, scenario.id)
                return True
        log.warning("update_scenario: id '%s' not found.", scenario.id)
        return False

    def get_scenario(self, scenario_id: str) -> Optional[ScenarioConfig]:
        """Retrieve a single scenario by ID.

        Args:
            scenario_id: The scenario's ``id`` field.

        Returns:
            Matching ScenarioConfig or None.
        """
        for s in self.config.scenarios:
            if s.id == scenario_id:
                return s
        return None
